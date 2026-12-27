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


_PART = re.compile(r"-(\d{5})-of-(\d{5})(?=\.gguf$)", re.IGNORECASE)
NOT_SPEECH = (
    "MeMo runs speech models in the faster-whisper (CTranslate2) format, and that repository "
    'is not one. Search Hugging Face for "faster-whisper" and the model\'s name.'
)


def parse(text: str) -> tuple[str, str]:
    """The repository, and the file when one was named, from what the user pasted.

    Accepts "owner/name", "owner/name:file.gguf", or the address of a page or a file.
    """
    text = text.strip().removeprefix(f"{HUB}/").split("?")[0].strip("/")
    text, _, named = text.partition(":")
    parts = text.split("/")
    repo = "/".join(parts[:2])
    rest = parts[2:]
    if rest[:1] in (["blob"], ["resolve"], ["tree"]):
        rest = rest[2:]  # the branch follows the word
    if not _REPO.fullmatch(repo):
        raise ModelProblem('Write the model as "owner/name", or paste its Hugging Face address.')
    file = named.strip() or "/".join(rest)
    return repo, file if file.lower().endswith(".gguf") else ""


def parts_of(name: str, names) -> list[str]:
    """All the pieces of a split GGUF file, the first one first; just the file otherwise."""
    found = _PART.search(name)
    if not found:
        return [name]
    start, total = name[: found.start()], found.group(2)
    pieces = [f"{start}-{number:05}-of-{total}.gguf" for number in range(1, int(total) + 1)]
    if any(piece not in names for piece in pieces):
        raise ModelProblem("Some parts of that split model are missing.")
    return pieces


def _size_of(name: str, files: dict[str, int]) -> int:
    return sum(files[piece] for piece in parts_of(name, files))


def _pick(kind: str, files: dict[str, int], wanted: str) -> tuple[tuple[str, int], ...]:
    """Which files of a repository make a model of this kind."""
    if kind == "stt":
        if not {"model.bin", "config.json"} <= files.keys():
            raise ModelProblem(NOT_SPEECH)
        return tuple((name, files[name]) for name in _SPEECH_FILES if name in files)
    gguf = sorted(name for name in files if name.lower().endswith(".gguf"))
    vision = [n for n in gguf if "mmproj" in n.lower()]
    # Split models count once, by their first part.
    weights = [
        n for n in gguf
        if n not in vision and (not (part := _PART.search(n)) or part.group(1) == "00001")
    ]
    if wanted:
        if wanted not in gguf or wanted in vision:
            raise ModelProblem("That file is not a model in the repository. Check its name.")
        best = parts_of(wanted, files)[0]
    else:
        top = [n for n in weights if "/" not in n]
        best = next((n for q in QUANTIZATIONS for n in top if q in n.lower()), None)
        if not best:  # any other quantization: the smallest one
            best = min(top or weights, key=lambda n: _size_of(n, files), default=None)
    if not best:
        raise ModelProblem("That repository has no GGUF model. Command models must be GGUF.")
    chosen = parts_of(best, files)
    seeing = sorted(
        (n for n in vision if "/" not in n), key=lambda n: ("f16" not in n.lower(), n))
    return tuple((name, files[name]) for name in [*chosen, *seeing[:1]])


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


def _id(entry: dict) -> str:
    number = entry.get("number", 1)
    return f"custom:{entry.get('repo')}" + (f"#{number}" if number != 1 else "")


def _plain(title: str) -> str:
    return re.sub(r"[^a-z0-9]", "", title.lower())


def _new(entry: dict, pending: list[Model]) -> tuple[dict, Model]:
    """Give the entry an id and a title that no listed model has, built-in ones included."""
    others = [*CATALOG.values(), *pending]
    ids, titles = {m.id for m in others}, {_plain(m.title) for m in others}
    number = 1
    while _id({**entry, "number": number}) in ids:
        number += 1
    entry = {**entry, "number": number}
    base = _model(entry).title
    title, copy = base, 1
    while _plain(title) in titles:
        copy += 1
        title = f"{base} ({copy})"
    entry["title"] = title
    return entry, _model(entry)


def local(kind: str, name: str, files: list[tuple[str, int]], pending: list[Model]
          ) -> tuple[dict, Model]:
    """The list entry for a model from the user's own files."""
    name = re.sub(r"[^\w.-]+", "-", name).strip("-._") or "model"
    if not re.match(r"[A-Za-z0-9]", name):
        name = f"model-{name}"
    entry = {"repo": LOCAL + name, "revision": "0" * 40, "kind": kind, "files": files}
    return _new(entry, pending)


def remember(path: Path, entry: dict) -> None:
    _write(path, [*(e for e in _read(path) if _id(e) != _id(entry)), entry])
    load(path)


_LANGUAGES = {
    "persian|farsi": "fa", "arabic": "ar", "turkish": "tr", "russian": "ru", "chinese|mandarin|zh": "zh",
    "japanese": "ja", "korean": "ko", "french": "fr", "german": "de", "spanish": "es", "italian": "it",
    "portuguese": "pt", "hindi": "hi", "urdu": "ur",
}


def language_of(name: str) -> str:
    """The language a speech model is made for, going by its name; English when it names none."""
    for words, code in _LANGUAGES.items():
        if re.search(rf"(?<![a-z])(?:{words})(?![a-z])", name.lower()):
            return code
    return "en"


def _model(entry: dict) -> Model:
    repo, revision, kind = entry["repo"], entry["revision"], entry["kind"]
    files = tuple((str(name), int(size)) for name, size in entry["files"])
    # The file is edited by hand at the user's risk, but never writes outside its folder.
    safe = all(
        not set(":\\") & set(name) and all(p and not p.startswith(".") for p in name.split("/"))
        for name, _ in files
    )
    if not (_REPO.fullmatch(repo) and _REVISION.fullmatch(revision) and files and safe):
        raise ValueError("not a model entry")
    total = sum(size for _, size in files)
    sees = "" if any("mmproj" in n.lower() for n, _ in files) else "; cannot look at the screen"
    return Model(
        _id(entry),
        "llm" if kind == "llm" else "stt",
        str(entry.get("title") or repo.split("/")[1].removesuffix("-GGUF")),
        repo,
        revision,
        files,
        math.ceil(total / 1e9 * 1.3) + 3,  # a rough estimate from the file size
        f"Added by you from {'your files' if repo.startswith(LOCAL) else repo}"
        f"{sees if kind == 'llm' else ''}",
        "Added by you",
        str(entry.get("language") or language_of(repo.split("/")[1])),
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


def add(path: Path, text: str, kind: str) -> Model:
    """Look the repository up and remember its model. Nothing is downloaded yet.

    It is always added as a new model, even beside one with the same name.
    """
    repo, wanted = parse(text)
    try:
        response = httpx.get(
            f"{HUB}/api/models/{repo}", params={"blobs": "true"}, follow_redirects=True, timeout=30
        )
        if response.status_code in (401, 403, 404):
            raise ModelProblem("Hugging Face has no public model with that name. Check the spelling.")
        response.raise_for_status()
        data = response.json()
        if kind == "llm" and (data.get("gguf") or {}).get("architecture") == "whisper":
            raise ModelProblem(WHISPER_GGUF)
        files = {item["rfilename"]: item["size"] for item in data["siblings"] if item.get("size")}
        chosen = _pick(kind, files, wanted)
        entry = {"repo": repo, "revision": data["sha"], "kind": kind, "files": chosen}
        entry, model = _new(entry, [])
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        raise ModelProblem("Could not read that model. Check your internet (or VPN) and try again.") from error
    remember(path, entry)
    return model


def remove(path: Path, model_id: str) -> None:
    _write(path, [e for e in _read(path) if _id(e) != model_id])
    load(path)
