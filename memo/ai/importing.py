"""Use model files the user downloaded themselves (browser, another computer, a USB stick).

A file belongs to a supported model when it has the exact size of the pinned version
(or of another known conversion of it) and, for small files, also the same name.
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
# The same models as published by LM Studio (lmstudio-community): same name, other size.
OTHER_SIZES = {
    "Qwen3.5-0.8B-Q4_K_M.gguf": 527502816,
    "Qwen3.5-2B-Q4_K_M.gguf": 1270808032,
    "Qwen3.5-4B-Q4_K_M.gguf": 2707513696,
    "Qwen3.5-9B-Q4_K_M.gguf": 5627044256,
    "Qwen3.5-27B-Q4_K_M.gguf": 16540271680,
    "Qwen3.5-35B-A3B-Q4_K_M.gguf": 21169116992,
}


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
            sizes = (size, OTHER_SIZES.get(name))
            same_size = [path for path, length in candidates if length in sizes]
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
    """The command models among these files that MeMo does not know."""
    taken = {source for item in found for source, _ in item.files}
    known = set()  # (name, size) of files MeMo has, or knows as part of a listed model
    for model in CATALOG.values():
        for name, size in model.files:
            if not model.custom or (model.folder(data_dir) / name).is_file():
                known.add((name, size))
        main = max(model.files, key=lambda item: item[1])[0]
        if main in OTHER_SIZES:
            known.add((main, OTHER_SIZES[main]))
    new = []
    for path, size in candidates:
        if path not in taken and (path.name, size) not in known:
            if custom_models.runs_commands(path):
                new.append((path, size))
                known.add((path.name, size))  # the same file twice is one model
    own = []
    for path, size in new:
        vision = _sees(path, len(new) == 1, candidates)
        entry, model = custom_models.local(
            path.name, size, (vision[0].name, vision[1]) if vision else None,
            {item.model.id for item in own},
        )
        files = [(path, path.name), *([(vision[0], vision[0].name)] if vision else [])]
        own.append(Found(model, tuple(files), entry))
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
        raise ImportProblem(f"Could not import the model: {error.strerror}") from error


def why_nothing(paths: Iterable[Path], data_dir: Path) -> str:
    """Why `find` found nothing among these, in words for the user."""
    candidates = _walk(paths)
    for model in CATALOG.values():
        main, size = max(model.files, key=lambda item: item[1])
        have = (model.folder(data_dir) / main).is_file()
        for path, length in candidates:
            # Every speech model calls its main file model.bin, so only the size tells.
            named = path.name == main and main != "model.bin"
            right = length in (size, OTHER_SIZES.get(main))
            if have and right and (named or size > LARGE):
                return f"{model.title} is already in MeMo."
    return (
        "No usable model was found there. Choose a GGUF command model, "
        "or the files of a speech model listed on this page."
    )
