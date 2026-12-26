"""Archive manager: duplicates, large and old files, folder suggestions and ZIP/TAR files.

Nothing is deleted or moved unless the user chooses it; removal goes to the recycle bin and
moving can be undone.
"""

import hashlib
import shutil
import tarfile
import time
import zipfile
from collections import defaultdict
from pathlib import Path

from send2trash import send2trash

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    field,
    form,
    item,
    items,
    note,
    text,
)
from memo.features.common import folder, fresh, size, source, target
from memo.tools import files
from memo.tools.base import Args, Risk, Tool, obj

MAX_FILES = 50_000
MAX_EXTRACT = 2_000_000_000
TYPES = {
    "Pictures": (".png", ".jpg", ".jpeg", ".gif", ".webp", ".heic", ".bmp", ".svg"),
    "Videos": (".mp4", ".mkv", ".mov", ".avi", ".webm"),
    "Music": (".mp3", ".wav", ".flac", ".m4a", ".ogg"),
    "Documents": (".pdf", ".docx", ".doc", ".txt", ".md", ".pptx", ".xlsx", ".csv", ".odt"),
    "Archives": (".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"),
    "Programs": (".exe", ".msi", ".deb", ".rpm", ".appimage", ".dmg", ".apk"),
    "Code": (".py", ".js", ".ts", ".java", ".c", ".cpp", ".go", ".rs", ".sh", ".html", ".css"),
}


# The first bytes of files whose name says nothing.
SIGNATURES = ((b"\x89PNG", "Pictures"), (b"\xff\xd8\xff", "Pictures"), (b"GIF8", "Pictures"),
              (b"%PDF", "Documents"), (b"PK\x03\x04", "Archives"), (b"\x1f\x8b", "Archives"),
              (b"ID3", "Music"), (b"OggS", "Music"), (b"\x1aE\xdf\xa3", "Videos"),
              (b"\x7fELF", "Programs"), (b"MZ", "Programs"), (b"#!", "Code"))


def kind_of(path: Path) -> str:
    """By the name, or by what is inside when the name has no known ending."""
    for name, found in TYPES.items():
        if path.suffix.lower() in found:
            return name
    try:
        with path.open("rb") as file:
            head = file.read(8)
    except OSError:
        return "Other"
    return next((name for mark, name in SIGNATURES if head.startswith(mark)), "Other")


def walk(root: Path) -> list[Path]:
    found = []
    for path in files._walk(root):
        if path.is_file() and not path.is_symlink():
            found.append(path)
            if len(found) >= MAX_FILES:
                break
    return found


def duplicates(root: Path) -> list[list[Path]]:
    """Groups of files with exactly the same content."""
    by_size = defaultdict(list)
    for path in walk(root):
        if count := path.stat().st_size:
            by_size[count].append(path)
    groups = defaultdict(list)
    for count, same in by_size.items():
        if len(same) < 2:
            continue
        for path in same:
            digest = hashlib.sha256()
            try:
                with path.open("rb") as file:
                    while block := file.read(1 << 20):
                        digest.update(block)
            except OSError:
                continue
            groups[count, digest.hexdigest()].append(path)
    return [sorted(g) for _, g in sorted(groups.items(), reverse=True) if len(g) > 1]


def report(root: Path) -> str:
    totals: dict = defaultdict(lambda: [0, 0])
    folders: dict = defaultdict(int)
    for path in walk(root):
        count = path.stat().st_size
        totals[kind_of(path)][0] += 1
        totals[kind_of(path)][1] += count
        relative = path.relative_to(root).parts
        folders[relative[0] if len(relative) > 1 else "."] += count
    lines = [f"{name}: {n} files, {size(total)}"
             for name, (n, total) in sorted(totals.items(), key=lambda x: -x[1][1])]
    lines.append("\nLargest folders:")
    lines += [f"{name}: {size(total)}"
              for name, total in sorted(folders.items(), key=lambda x: -x[1])[:10]]
    return "\n".join(lines)


def plan(root: Path) -> list[tuple[Path, Path]]:
    """Loose files of a folder, each with the subfolder of its kind."""
    return [(p, root / kind_of(p) / p.name) for p in sorted(root.iterdir())
            if p.is_file() and not p.is_symlink() and not p.name.startswith(".")
            and kind_of(p) != "Other"]


def entries(path: Path) -> list[tuple[str, int]]:
    """What an archive holds, without extracting it."""
    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                return [(i.filename, i.file_size) for i in archive.infolist() if not i.is_dir()]
        if tarfile.is_tarfile(path):
            with tarfile.open(path) as archive:
                return [(m.name, m.size) for m in archive.getmembers() if m.isfile()]
    except (OSError, zipfile.BadZipFile, tarfile.TarError) as error:
        raise FeatureError("The archive is damaged.") from error
    raise FeatureError("ZIP and TAR archives are supported.")


def extract(path: Path, goal: Path) -> int:
    """Into a new folder. Links and names that climb out are skipped."""
    listed = entries(path)
    if sum(n for _, n in listed) > MAX_EXTRACT or len(listed) > MAX_FILES:
        raise FeatureError("The archive is too large to extract safely.")
    wanted = {name for name, _ in listed if not name.startswith(("/", "\\"))
              and ".." not in Path(name.replace("\\", "/")).parts and ":" not in name}
    goal.mkdir(parents=True)
    count = 0
    opener = zipfile.ZipFile if zipfile.is_zipfile(path) else tarfile.open
    with opener(path) as archive:
        for name in wanted:
            out = goal / name
            out.parent.mkdir(parents=True, exist_ok=True)
            reader = archive.open(name) if opener is zipfile.ZipFile else archive.extractfile(name)
            with reader as data, out.open("wb") as file:
                shutil.copyfileobj(data, file)
            count += 1
    return count


def compress(chosen: Path, goal: Path) -> int:
    members = walk(chosen) if chosen.is_dir() else [chosen]
    with zipfile.ZipFile(goal, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in members:
            if path != goal:
                archive.write(path, path.relative_to(chosen.parent).as_posix())
    return len(members)


class Archive(Feature):
    id = "archive"
    title = "Archive manager"
    summary = "Duplicates, large and old files, sorting and ZIP files"
    group = "Files"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.root: Path | None = None
        self.found: list[tuple[Path, str]] = []
        self.moves: list[tuple[Path, Path]] = []
        self.done: list[tuple[Path, Path]] = []
        self.result = ""

    def need(self) -> Path:
        if not self.root:
            raise FeatureError("Choose a folder first.")
        return self.root

    def large(self, root: Path, count: int = 30):
        every = sorted(walk(root), key=lambda p: -p.stat().st_size)[:count]
        return [(p, size(p.stat().st_size)) for p in every]

    def old(self, root: Path, days: int = 365):
        limit = time.time() - days * 86400
        found = [p for p in walk(root)
                 if max(p.stat().st_mtime, p.stat().st_atime) < limit]
        found.sort(key=lambda p: -p.stat().st_size)
        return [(p, time.strftime("%Y-%m-%d", time.localtime(p.stat().st_mtime)))
                for p in found[:100]]

    def tools(self) -> list[Tool]:
        async def analyze_folder(args: Args) -> str:
            import asyncio

            root = folder(args["folder"])
            same = await asyncio.to_thread(duplicates, root)
            lines = [report(root), f"\n{len(same)} groups of identical files."]
            lines += [" = ".join(str(p.relative_to(root)) for p in g) for g in same[:15]]
            return "\n".join(lines)[:4000]

        async def extract_archive(args: Args) -> str:
            path = source(args["path"])
            goal = fresh(path.with_name(path.name.split(".")[0] + " extracted"))
            return f"Extracted {extract(path, goal)} files into {goal}."

        async def compress_files(args: Args) -> str:
            chosen = files.resolve(args["path"])
            goal = target("", chosen.with_name(chosen.name + ".zip"))
            return f"Packed {compress(chosen, goal)} files into {goal}."

        return [
            Tool("analyze_folder", "Sizes by type and folder, and identical files.",
                 obj(["folder"], folder={"type": "string"}), Risk.LOW, analyze_folder),
            Tool("extract_archive", "Extract a ZIP or TAR into a new folder.",
                 obj(["path"], path={"type": "string"}), Risk.MEDIUM, extract_archive),
            Tool("compress_files", "Pack a file or folder into a ZIP.",
                 obj(["path"], path={"type": "string"}), Risk.MEDIUM, compress_files),
        ]

    def page(self):
        blocks = [form("load", "Choose", field("folder", "Folder", "folder",
                                               str(self.root or "")))]
        if self.root:
            blocks += [
                form("report", "Space report"),
                form("same", "Find duplicates"),
                form("big", "Find large files"),
                form("unused", "Find old files",
                     field("days", "Not used for days", "number", 365)),
                form("sort", "Suggest folders"),
            ]
            blocks.append(items(
                [item(str(p.relative_to(self.root)), detail,
                      button("Move to recycle bin", "trash", "Move this file to the recycle bin?",
                             path=str(p)))
                 for p, detail in self.found if p.exists()], "Nothing to show."))
            if self.moves:
                blocks += [text("\n".join(f"{a.name} → {b.parent.name}/" for a, b in self.moves)),
                           form("move", "Move the files")]
            if self.done:
                blocks.append(form("back", "Undo the move"))
        blocks += [
            form("look", "Show contents", field("path", "Archive", "file")),
            form("open", "Extract", field("path", "Archive", "file")),
            form("pack", "Compress", field("path", "File or folder", "folder")),
        ]
        if self.result:
            blocks.append(text(self.result))
        blocks.append(note("Nothing is deleted or moved without your choice."))
        return blocks

    def act_load(self, args):
        self.root = folder(args.get("folder"))
        self.found, self.moves, self.done, self.result = [], [], [], ""

    def act_report(self, _):
        self.result = report(self.need())

    def act_same(self, _):
        root = self.need()
        groups = duplicates(root)[:40]
        self.found = [(p, f"same as {g[0].relative_to(root)}") for g in groups for p in g[1:]]
        return f"{len(groups)} groups of identical files."

    def act_big(self, _):
        self.found = self.large(self.need())

    def act_unused(self, args):
        self.found = self.old(self.need(), max(1, int(args.get("days") or 365)))

    def act_sort(self, _):
        self.moves = plan(self.need())
        if not self.moves:
            return "The files are already sorted."

    def act_move(self, _):
        moves, self.moves, self.done = self.moves, [], []
        for old, new in moves:
            if old.is_file():
                new.parent.mkdir(exist_ok=True)
                new = fresh(new)
                old.rename(new)
                self.done.append((old, new))
        return f"{len(self.done)} files moved."

    def act_back(self, _):
        count = 0
        for old, new in self.done:
            if new.is_file() and not old.exists():
                new.rename(old)
                count += 1
        self.done = []
        return f"{count} files moved back."

    def act_trash(self, args):
        path = files.resolve(str(args.get("path", "")))
        if path not in {p for p, _ in self.found} or not path.is_file():
            raise FeatureError("That file does not exist.")
        send2trash(path)
        self.found = [(p, d) for p, d in self.found if p != path]
        return "Moved to the recycle bin."

    def act_look(self, args):
        listed = entries(source(args.get("path")))
        self.result = "\n".join(f"{name}  ({size(n)})" for name, n in listed[:200])

    def act_open(self, args):
        path = source(args.get("path"))
        goal = fresh(path.with_name(path.name.split(".")[0] + " extracted"))
        count = extract(path, goal)
        return {"message": f"{count} files extracted.", "output": str(goal)}

    def act_pack(self, args):
        chosen = files.resolve(str(args.get("path", "")))
        if not chosen.exists() or chosen == Path.home().resolve():
            raise FeatureError("Choose a file or folder first.")
        goal = target("", chosen.with_name(chosen.name + ".zip"))
        return {"message": f"{compress(chosen, goal)} files packed.", "output": str(goal)}
