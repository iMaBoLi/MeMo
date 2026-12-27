"""Use model files the user downloaded themselves (browser, another computer, a USB stick).

A file belongs to a supported model when it has the exact size of the pinned version
and, for small files, also the same name.
Any other GGUF command model becomes a model of the user's own.
"""

import os
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from memo.ai import custom_models
from memo.ai.models import CATALOG, Model

LARGE = 50_000_000  # a file this big is recognized by its size, even when renamed
MAX_DEPTH = 4
MAX_SEEN = 5000
CHUNK = 1 << 22
class ImportProblem(Exception):
    """A failure whose message is safe to show to the user."""


@dataclass(frozen=True)
class Found:
    model: Model
    files: tuple[tuple[Path, str], ...]  # (file the user has, its name in MeMo)
    entry: dict | None = None  # to remember a model of the user's own

    @property
    def size(self) -> int:
        return sum(source.stat().st_size for source, _ in self.files)


def _walk(paths: Iterable[Path]) -> list[tuple[Path, int]]:
    seen: list[tuple[Path, int]] = []
    for path in paths:
        if path.is_file():
            seen.append((path, path.stat().st_size))
            continue
        for folder, folders, files in os.walk(path):
            if len(Path(folder).relative_to(path).parts) >= MAX_DEPTH:
                folders.clear()
            for name in files:
                try:
                    seen.append((Path(folder, name), Path(folder, name).stat().st_size))
                except OSError:
                    continue  # unreadable or a broken link
                if len(seen) >= MAX_SEEN:
                    return seen
    return seen


def find(paths: Iterable[Path], data_dir: Path) -> list[Found]:
    """Which supported models have files among these that MeMo does not have yet."""
    candidates = _walk(paths)
    found = []
    for model in CATALOG.values():
        missing = model.missing(data_dir)
        matches = {}
        for name, size in missing:
            same_size = [path for path, length in candidates if length == size]
            same_name = [path for path in same_size if path.name == name]
            if same_name or (same_size and size > LARGE):
                matches[name] = (same_name or same_size)[0]
        # Small files are shared between models: the main file decides which one it is.
        main = max(model.files, key=lambda item: item[1])[0]
        have_main = (model.folder(data_dir) / main).is_file()
        if matches and (main in matches or have_main):
            found.append(Found(model, tuple((path, name) for name, path in matches.items())))
    return found + _own(candidates, found, data_dir)


def _sees(weights: Path, alone: bool, candidates: list[tuple[Path, int]]):
    """The vision file that goes with these weights, if it can be told which."""

    def plain(name: str) -> str:
        name = name.lower().removesuffix(".gguf").replace("mmproj", "")
        return re.sub(r"(bf16|f16|f32|q8_0)", "", name).strip("-._")

    offered = dict(candidates)
    for path in weights.parent.glob("*.gguf"):  # also beside a single chosen file
        offered.setdefault(path, path.stat().st_size)
    vision = sorted(
        ((p, s) for p, s in offered.items() if "mmproj" in p.name.lower()),
        key=lambda item: ("f16" not in item[0].name.lower(), item[0].name),
    )
    for path, size in vision:
        model = plain(path.name)
        if path.parent == weights.parent and model and plain(weights.name).startswith(model):
            return path, size
    chosen = [(p, s) for p, s in candidates if "mmproj" in p.name.lower()]
    return chosen[0] if alone and len(chosen) == 1 else None


def _own(candidates: list[tuple[Path, int]], found: list[Found], data_dir: Path) -> list[Found]:
    """The command and speech models among these files that MeMo does not know."""
    taken = {source for item in found for source, _ in item.files}
    known = set()  # (name, size) of files MeMo has, or knows as part of a listed model
    for model in CATALOG.values():
        for name, size in model.files:
            if not model.custom or (model.folder(data_dir) / name).is_file():
                known.add((name, size))
    sizes = dict(candidates)
    new = []
    for path, size in candidates:
        if path not in taken and (path.name, size) not in known:
            if custom_models.runs_commands(path):
                new.append((path, size))
                known.add((path.name, size))  # the same file twice is one model
    own: list[Found] = []

    def add(kind: str, name: str, sources: list[tuple[Path, int]]) -> None:
        entry, model = custom_models.local(
            kind, name, [(p.name, s) for p, s in sources], {item.model.id for item in own})
        own.append(Found(model, tuple((p, p.name) for p, _ in sources), entry))

    for path, size in new:
        vision = _sees(path, len(new) == 1, candidates)
        add("llm", path.stem, [(path, size), *([vision] if vision else [])])
    # Models split into several files: listed by their first part.
    for path, size in candidates:
        if "-00001-of-" not in path.name or path in taken or (path.name, size) in known:
            continue
        if custom_models.architecture(path) in ("", "whisper", "clip"):
            continue
        offered = {p.name: (p, s) for p, s in sizes.items() if p.parent == path.parent}
        try:
            pieces = custom_models.parts_of(path.name, offered)
        except custom_models.ModelProblem:
            continue
        vision = _sees(path, not new, candidates)
        add("llm", path.name.split("-00001-of-")[0],
            [*(offered[piece] for piece in pieces), *([vision] if vision else [])])
    # A speech model is a folder with the files faster-whisper reads.
    for path, size in candidates:
        if path.name != "model.bin" or path in taken or ("model.bin", size) in known:
            continue
        beside = {p.name: (p, s) for p, s in sizes.items() if p.parent == path.parent}
        for extra in path.parent.glob("*"):  # also when only model.bin was chosen
            if extra.is_file():
                beside.setdefault(extra.name, (extra, extra.stat().st_size))
        if "config.json" in beside:
            known.add(("model.bin", size))
            add("stt", path.parent.name,
                [beside[n] for n in custom_models._SPEECH_FILES if n in beside])
    return own


def install(found: Found, data_dir: Path, progress: Callable[[int], None]) -> None:
    """Link or copy the files into MeMo's data folder. The originals are not changed."""
    folder = found.model.folder(data_dir)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        for source, name in found.files:
            partial = folder / f"{name}.partial"
            partial.unlink(missing_ok=True)
            try:
                os.link(source, partial)  # same disk: instant and takes no extra space
                progress(partial.stat().st_size)
            except OSError:
                with source.open("rb") as reading, partial.open("wb") as writing:
                    while chunk := reading.read(CHUNK):
                        writing.write(chunk)
                        progress(len(chunk))
            partial.replace(folder / name)
    except OSError as error:
        raise ImportProblem("Could not import the model. Check free disk space and that the file can be "
                f"read. ({error.strerror})") from error


def why_nothing(paths: Iterable[Path], data_dir: Path) -> str:
    """Why `find` found nothing among these, in words for the user."""
    candidates = _walk(paths)
    for model in CATALOG.values():
        main, size = max(model.files, key=lambda item: item[1])
        have = (model.folder(data_dir) / main).is_file()
        for path, length in candidates:
            # Every speech model calls its main file model.bin, so only the size tells.
            named = path.name == main and main != "model.bin"
            right = length == size
            if have and right and (named or size > LARGE):
                return f"{model.title} is already in MeMo."
    return (
        "No usable model was found there. Choose a GGUF command model, "
        "or the folder of a faster-whisper speech model."
    )
