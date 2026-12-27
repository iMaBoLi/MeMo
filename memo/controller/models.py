"""Which local models there are, and getting them onto this computer."""

import logging
import shutil
import threading
import time
from pathlib import Path
from typing import Any

from memo.ai import custom_models, engine, hardware, importing
from memo.ai.download import DownloadError, download
from memo.ai.models import CATALOG, Model
from memo.settings import config
from memo.settings.config import Settings, load_settings
from memo.voice import languages

log = logging.getLogger(__name__)

ENGINE_SIZE = 40_000_000  # roughly; only used for the progress bar
SPOKEN_SECONDS = 3  # the window asks several times a second; the files rarely change
_spoken: tuple[float, tuple, list[str]] = (0.0, (), [])


def wanted_models(settings: Settings) -> list[Model]:
    if not settings.local:
        return []
    return [CATALOG[settings.local_model], CATALOG[settings.stt_model]]


def missing(settings: Settings) -> list[dict[str, Any]]:
    """What still has to be downloaded before MeMo can start."""
    if not settings.local:
        return []
    found = []
    if not engine.installed(settings.data_dir, engine.use_gpu(settings.local_gpu)):
        found.append({"name": "AI engine (llama.cpp)", "size": ENGINE_SIZE})
    for model in wanted_models(settings):
        if files := model.missing(settings.data_dir):
            found.append({"name": model.title, "size": sum(size for _, size in files)})
    return found


def spoken(settings: Settings) -> list[str]:
    """The languages that can be chosen: those of the downloaded speech models."""
    global _spoken
    if not settings.local:
        return [*languages.CODES, languages.AUTOMATIC]
    wanted = (settings.stt_model, settings.data_dir, len(CATALOG))
    found_at, asked, found = _spoken
    if asked != wanted or time.monotonic() - found_at > SPOKEN_SECONDS:
        found = languages.offered(
            model.languages
            for model in CATALOG.values()
            if model.kind == "stt"
            and (model.id == settings.stt_model or not model.missing(settings.data_dir))
        )
        _spoken = (time.monotonic(), wanted, found)
    return found


class Cancelled(Exception):
    """The user stopped a download; what arrived is kept and continued next time."""


class ModelsMixin:
    def models(self) -> dict[str, Any]:
        """The local models, and which of them suit this computer."""
        settings = load_settings()
        computer = hardware.detect()
        best = hardware.recommend(
            computer, settings.language, hardware.free_disk_gb(settings.data_dir)
        )
        chosen = (settings.local_model, settings.stt_model) if settings.local else ()
        return {
            "reason": best.reason,
            "best_in_use": chosen == (best.llm, best.speech),
            "hardware": {
                "ram": computer.ram_gb,
                "cores": computer.cores,
                "gpu": computer.gpu,
                "vram": computer.vram_gb,
                "disk": hardware.free_disk_gb(settings.data_dir),
            },
            "models": [
                {
                    "id": model.id,
                    "kind": model.kind,
                    "title": model.title,
                    "note": model.note,
                    "size": model.size,
                    "ram": model.ram_gb,
                    "installed": not model.missing(settings.data_dir),
                    "selected": model.id in chosen,
                    "recommended": model.id in (best.llm, best.speech),
                    "fits": hardware.fits(computer, model.ram_gb),
                    "custom": model.custom,
                }
                for model in CATALOG.values()
            ],
        }

    def use(self, model_id: str) -> None:
        """Switch to a local model, downloading it first when needed."""
        model = CATALOG.get(str(model_id))
        if not model or self._phase in ("downloading", "loading") or self._fetching(model.id):
            return
        key = "LOCAL_MODEL" if model.kind == "llm" else "STT_MODEL"
        self._restart({"MEMO_AI": "local", key: model.id})
        self.install()

    def choose(self, llm: str, speech: str, language: str = "") -> None:
        """The models picked on the first screen; "Download and start" fetches them."""
        if self._phase in ("downloading", "loading"):
            return
        picked = {"LOCAL_MODEL": CATALOG.get(str(llm)), "STT_MODEL": CATALOG.get(str(speech))}
        kinds = {"LOCAL_MODEL": "llm", "STT_MODEL": "stt"}
        values = {k: m.id for k, m in picked.items() if m and m.kind == kinds[k]}
        if language:
            values["MEMO_LANGUAGE"] = languages.known(str(language))
        config.save(values)

    def fetch(self, model_id: str) -> None:
        """Download a model without switching to it; MeMo keeps working meanwhile."""
        model = CATALOG.get(str(model_id))
        if not model or self._phase in ("downloading", "loading"):
            return
        with self._lock:
            if self._fetch or self._import:
                return
            self._cancel.clear()
            self._fetch = {"id": model.id, "done": 0, "total": model.size}
        threading.Thread(target=self._fetch_model, args=(model,), daemon=True).start()

    def cancel_fetch(self) -> None:
        self._cancel.set()

    def delete_model(self, model_id: str) -> None:
        """Remove a model's files; one the user added is also taken off the list."""
        settings = load_settings()
        model = CATALOG.get(str(model_id))
        in_use = [m.id for m in wanted_models(settings)] if self._phase != "setup" else []
        if not model or model.id in in_use or self._fetching(model.id) or self._import:
            return
        shutil.rmtree(model.folder(settings.data_dir), ignore_errors=True)
        if model.custom:
            custom_models.remove(self._custom_file(), model.id)
        self._emit("models_changed")

    def add_model(self, repo: str) -> str:
        """Add a model from Hugging Face to the list; return what happened."""
        try:
            model = custom_models.add(self._custom_file(), str(repo))
        except custom_models.ModelProblem as error:
            return str(error)
        except OSError as error:
            return f"Could not save the model list: {error.strerror}"
        kind = "command" if model.kind == "llm" else "speech"
        return f"Added {model.title} to the {kind} models."

    def import_models(self, folder: bool) -> None:
        """Ask for files the user downloaded and bring in the supported models."""
        if self._import or self._fetch or self._phase in ("downloading", "loading"):
            return
        if not (paths := self.pick_paths(folder is True)):
            return
        self._import = (0, 0)
        threading.Thread(target=self._bring_in, args=([Path(p) for p in paths],)).start()

    def use_recommended(self) -> None:
        """Switch to the models that suit this computer, downloading what is missing."""
        if self._fetch or self._phase in ("downloading", "loading"):
            return
        settings = load_settings()
        best = hardware.recommend(
            hardware.detect(), settings.language, hardware.free_disk_gb(settings.data_dir)
        )
        self._restart({"MEMO_AI": "local", "LOCAL_MODEL": best.llm, "STT_MODEL": best.speech})
        self.install()

    def install(self) -> None:
        if not any(self._fetching(m.id) for m in wanted_models(load_settings())):
            self._begin("downloading")

    def _fetching(self, model_id: str) -> bool:
        return bool(self._fetch and self._fetch["id"] == model_id)

    def _custom_file(self) -> Path:
        return load_settings().data_dir / "config" / "custom_models.json"

    def _fetch_model(self, model: Model) -> None:
        data_dir = load_settings().data_dir
        folder = model.folder(data_dir)

        def progress(count: int) -> None:
            if self._cancel.is_set():
                raise Cancelled
            self._fetch["done"] += count

        try:
            missing_files = model.missing(data_dir)
            self._fetch["done"] = model.size - sum(size for _, size in missing_files)
            for name, _ in missing_files:
                download(model.url(name), folder / name, progress)
            self._emit("fetched", ok=True, text=f"{model.title} is downloaded.")
        except Cancelled:
            self._emit("fetched", ok=True, text="Download stopped. It continues where it stopped.")
        except (DownloadError, OSError) as error:
            self._emit("fetched", ok=False, text=str(error))
        finally:
            self._fetch = None

    def _bring_in(self, paths: list[Path]) -> None:
        data_dir = load_settings().data_dir
        try:
            found = importing.find(paths, data_dir)
            if not found:
                self._emit("imported", ok=False, text=importing.why_nothing(paths, data_dir))
                return
            total = sum(item.size for item in found)
            self._import = (0, total)

            def progress(count: int) -> None:
                self._import = (self._import[0] + count, total)

            for item in found:
                importing.install(item, data_dir, progress)
                if item.entry:
                    custom_models.remember(self._custom_file(), item.entry)
                    self._emit("models_changed")
            names = []
            for item in found:
                rest = sum(size for _, size in item.model.missing(data_dir))
                note = f" ({rest / 1e6:.0f} MB more will be downloaded)" if rest else ""
                names.append(item.model.title + note)
            self._emit("imported", ok=True, text=f"Imported: {', '.join(names)}.")
        except (importing.ImportProblem, OSError) as error:
            self._emit("imported", ok=False, text=str(error))
        finally:
            self._import = None

    def _progress(self, count: int) -> None:
        self._done += count

    def _download(self, settings: Settings) -> None:
        needs = missing(settings)
        if not needs:
            return
        self._total = sum(item["size"] for item in needs)
        if settings.local:
            engine.ensure_engine(
                settings.data_dir, engine.use_gpu(settings.local_gpu), self._progress
            )
        for model in wanted_models(settings):
            folder: Path = model.folder(settings.data_dir)
            for name, _ in model.missing(settings.data_dir):
                download(model.url(name), folder / name, self._progress)
