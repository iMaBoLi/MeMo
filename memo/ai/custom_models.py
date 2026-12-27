"""Models the user adds from Hugging Face, kept in config/custom_models.json.

A command model is a GGUF file (with an optional "mmproj" file, which lets it
see the screen). A speech model is a faster-whisper folder. The exact version
found when the model is added is the one that is downloaded.
"""

import json
import logging
import math
import re
from pathlib import Path

import httpx

from memo.ai.models import BUILT_IN, CATALOG, HUB, Model

log = logging.getLogger(__name__)

_REPO = re.compile(r"[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*")
_REVISION = re.compile(r"[0-9a-f]{40}")
_SPEECH_FILES = (
    "config.json",
    "model.bin",
    "preprocessor_config.json",
    "tokenizer.json",
    "vocabulary.json",
    "vocabulary.txt",
)
QUANTIZATIONS = ("q4_k_m", "q4_k_s", "q4_0", "q5_k_m", "q8_0")  # best first


class ModelProblem(Exception):
    """A failure whose message is safe to show to the user."""


WHISPER_GGUF = (
    "That is a Whisper speech model in GGUF format, which MeMo cannot run. "
    "For speech, add a faster-whisper model."
)


def repo_id(text: str) -> str:
    """ "owner/name" from what the user pasted, which may be the page's address."""
    text = text.strip().removeprefix(f"{HUB}/").strip("/")
    text = "/".join(text.split("/")[:2])
    if not _REPO.fullmatch(text):
        raise ModelProblem('Write the model as "owner/name", as on its Hugging Face page.')
    return text


def _pick(files: dict[str, int]) -> tuple[str, tuple[tuple[str, int], ...]]:
    """Which files of a repository make a model, and of which kind."""
    if {"model.bin", "config.json", "tokenizer.json"} <= files.keys():
        return "stt", tuple((name, files[name]) for name in _SPEECH_FILES if name in files)
    gguf = sorted(name for name in files if name.lower().endswith(".gguf"))
    weights = [n for n in gguf if "mmproj" not in n.lower() and "-of-" not in n]
    best = next((n for q in QUANTIZATIONS for n in weights if q in n.lower()), None)
    if not best:
        raise ModelProblem(
            "That repository has no supported model: it needs a single GGUF file "
            f"({', '.join(QUANTIZATIONS).upper()}) or a faster-whisper model."
        )
    vision = sorted(
        (n for n in gguf if "mmproj" in n.lower()), key=lambda n: ("f16" not in n.lower(), n)
    )
    return "llm", tuple((name, files[name]) for name in [best, *vision[:1]])


LOCAL = "local/"  # the owner of models added from files; there is nothing to download
_NOT_COMMANDS = ("whisper", "clip")  # speech models and the vision part of a model


def architecture(path: Path) -> str:
    """What kind of network a GGUF file holds; "" when it is not a readable GGUF."""
    sizes = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}

    def number(file, size=8):
        data = file.read(size)
        if len(data) != size:
            raise ValueError("cut short")
        return int.from_bytes(data, "little")

    def text(file):
        size = number(file)
        if size > 1_000_000:
            raise ValueError("not text")
        return file.read(size).decode("utf-8", "replace")

    try:
        with path.open("rb") as file:
            if file.read(4) != b"GGUF" or number(file, 4) < 2:
                return ""
            number(file)  # tensors
            for _ in range(min(number(file), 100)):  # the architecture comes first
                key, kind = text(file), number(file, 4)
                if key == "general.architecture" and kind == 8:
                    return text(file)
                if kind == 8:
                    text(file)
                elif kind in sizes:
                    file.seek(sizes[kind], 1)
                else:
                    break  # a list before the architecture: not a file we know
    except (OSError, ValueError):
        pass
    return ""


def runs_commands(path: Path) -> bool:
    """Whether this file can be tried as a command model (split files cannot)."""
    name = path.name.lower()
    if not name.endswith(".gguf") or "mmproj" in name or "-of-" in name:
        return False
    return architecture(path) not in ("", *_NOT_COMMANDS)


def local(
    weights: str, size: int, vision: tuple[str, int] | None, taken: set[str]
) -> tuple[dict, Model]:
    """The list entry for a command model from the user's own files."""
    name = re.sub(r"[^\w.-]+", "-", Path(weights).stem).strip("-._") or "model"
    if not re.match(r"[A-Za-z0-9]", name):
        name = f"model-{name}"
    repo, number = LOCAL + name, 1
    while f"custom:{repo}" in CATALOG or f"custom:{repo}" in taken:  # same name, other file
        number += 1
        repo = f"{LOCAL}{name}-{number}"
    files = [(weights, size), *([vision] if vision else [])]
    entry = {"repo": repo, "revision": "0" * 40, "kind": "llm", "files": files}
    return entry, _model(entry)


def remember(path: Path, entry: dict) -> None:
    _write(path, [*(e for e in _read(path) if e.get("repo") != entry["repo"]), entry])
    load(path)


def _model(entry: dict) -> Model:
    repo, revision, kind = entry["repo"], entry["revision"], entry["kind"]
    files = tuple((str(name), int(size)) for name, size in entry["files"])
    # The file is edited by hand at the user's risk, but never writes outside its folder.
    safe = all(name == Path(name).name and not name.startswith(".") for name, _ in files)
    if not (_REPO.fullmatch(repo) and _REVISION.fullmatch(revision) and files and safe):
        raise ValueError("not a model entry")
    largest = max(size for _, size in files)
    sees = "" if len(files) > 1 else "; cannot look at the screen"
    return Model(
        f"custom:{repo}",
        "llm" if kind == "llm" else "stt",
        repo.split("/")[1].removesuffix("-GGUF"),
        repo,
        revision,
        files,
        math.ceil(largest / 1e9 * 1.3) + 3,  # a rough estimate from the file size
        f"Added by you from {'your files' if repo.startswith(LOCAL) else repo}"
        f"{sees if kind == 'llm' else ''}",
    )


def _read(path: Path) -> list[dict]:
    try:
        found = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        log.warning("Could not read %s", path, exc_info=True)
        return []
    return found if isinstance(found, list) else []


def _write(path: Path, entries: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries, indent=2), encoding="utf-8")


def load(path: Path) -> None:
    """Make CATALOG the built-in models plus the ones in the file."""
    added = {}
    for entry in _read(path):
        try:
            model = _model(entry)
        except (KeyError, TypeError, ValueError):
            log.warning("Skipped a damaged entry in %s", path)
            continue
        # Earlier versions listed a Whisper GGUF as a command model; it cannot run.
        named = model.files[0][0].lower()
        if model.kind == "llm" and not model.repo.startswith(LOCAL) and "whisper" in named:
            log.warning("Skipped %s: a Whisper GGUF cannot take commands", model.repo)
            continue
        added[model.id] = model
    for gone in CATALOG.keys() - BUILT_IN - added.keys():
        CATALOG.pop(gone, None)
    CATALOG.update(added)


def add(path: Path, text: str) -> Model:
    """Look the repository up and remember its model. Nothing is downloaded yet."""
    repo = repo_id(text)
    try:
        response = httpx.get(
            f"{HUB}/api/models/{repo}", params={"blobs": "true"}, follow_redirects=True, timeout=30
        )
        if response.status_code in (401, 403, 404):
            raise ModelProblem("Hugging Face has no public model with that name. Check the spelling.")
        response.raise_for_status()
        data = response.json()
        if (data.get("gguf") or {}).get("architecture") == "whisper":
            raise ModelProblem(WHISPER_GGUF)
        files = {
            item["rfilename"]: item["size"]
            for item in data["siblings"]
            if "/" not in item["rfilename"] and item.get("size")
        }
        kind, chosen = _pick(files)
        entry = {"repo": repo, "revision": data["sha"], "kind": kind, "files": chosen}
        model = _model(entry)
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        raise ModelProblem("Could not read that model. Check your internet (or VPN) and try again.") from error
    _write(path, [*(e for e in _read(path) if e.get("repo") != repo), entry])
    load(path)
    return model


def remove(path: Path, model_id: str) -> None:
    _write(path, [e for e in _read(path) if f"custom:{e.get('repo')}" != model_id])
    load(path)
