"""File conversion centre: images, documents, sound and video, one or many, on this computer."""

import io
from pathlib import Path

from memo.features import docmodel, media, tables
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    field,
    form,
    item,
    items,
    note,
)
from memo.features.common import folder, size, source, target
from memo.features.documents import FORMATS
from memo.tools.base import Args, Risk, Tool, ToolError, obj

IMAGES = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP", ".bmp": "BMP",
          ".gif": "GIF", ".tiff": "TIFF", ".ico": "ICO", ".pdf": "PDF"}
PICTURE_SOURCES = tuple(k for k in IMAGES if k != ".pdf")
QUALITY = {"high": 95, "medium": 82, "low": 60}
TARGETS = ["png", "jpg", "webp", "bmp", "gif", "tiff", "ico", "pdf", "docx", "md", "txt",
           "html", "xlsx", "csv", "json", "mp3", "wav", "m4a", "flac", "ogg", "mp4", "mkv", "mov"]
BUILT_IN = [{"name": "Small photo", "to": "jpg", "quality": "medium", "height": 1080},
            {"name": "Web image", "to": "webp", "quality": "medium", "height": 1440},
            {"name": "Phone video", "to": "mp4", "quality": "medium", "height": 720},
            {"name": "Voice", "to": "mp3", "quality": "low", "height": 0}]


def family(path: Path) -> str:
    kind = path.suffix.lower()
    if kind in PICTURE_SOURCES:
        return "image"
    if kind in media.AUDIO + media.VIDEO:
        return "media"
    if kind in tables.KINDS:
        return "table"
    return "document" if kind in docmodel.KINDS else ""


def _picture(path: Path, to: str, quality: str, height: int) -> tuple[object, dict]:
    from PIL import Image, ImageOps

    picture = ImageOps.exif_transpose(Image.open(path))
    if height and picture.height > height:
        picture = picture.resize(
            (max(1, round(picture.width * height / picture.height)), height))
    kind = IMAGES[f".{to}"]
    if kind in ("JPEG", "PDF", "BMP") and picture.mode != "RGB":
        flat = Image.new("RGB", picture.size, "white")
        flat.paste(picture, mask=picture.convert("RGBA").getchannel("A"))
        picture = flat
    options = {"format": kind}
    if kind in ("JPEG", "WEBP"):
        options["quality"] = QUALITY[quality]
    return picture, options


def convert(path: Path, to: str, quality: str = "medium", height: int = 0,
            output: str = "") -> Path:
    to = to.lower().lstrip(".")
    kind = family(path)
    if to not in TARGETS or quality not in QUALITY:
        raise FeatureError("Choose a format.")
    made = target(output, path.with_suffix(f".{to}"))
    try:
        if kind == "image" and f".{to}" in IMAGES:
            picture, options = _picture(path, to, quality, height)
            picture.save(made, **options)
        elif kind == "media" and f".{to}" in media.AUDIO + media.VIDEO:
            media.write([(path, 0, 0)], made, quality, height)
        elif kind == "table" and to in ("xlsx", "csv", "json", "pdf"):
            tables.save(made, *tables.load(path))
        elif kind == "document" and to in FORMATS:
            docmodel.write(docmodel.read(path), made)
        else:
            raise FeatureError(f"{path.suffix} cannot be converted to {to}.")
    except (OSError, ValueError) as error:
        made.unlink(missing_ok=True)
        raise FeatureError(f"{path.name} could not be converted.") from error
    return made


def estimate(path: Path, to: str, quality: str, height: int) -> str:
    """What the result will roughly be, before it is made."""
    if family(path) == "image" and f".{to}" in IMAGES:
        picture, options = _picture(path, to, quality, height)
        buffer = io.BytesIO()
        picture.save(buffer, **options)
        return f"{picture.width}×{picture.height}, {size(buffer.tell())}"
    if family(path) == "media":
        facts = media.info(path)
        video = facts["video"] and f".{to}" in media.VIDEO
        tall = min(height or facts["height"], facts["height"]) if video else 0
        total = media.estimate(facts["seconds"], quality, video, tall)
        return f"≈ {size(total)}"
    return f"≈ {size(path.stat().st_size)}"


class Conversion(Feature):
    id = "convert"
    title = "File conversion"
    summary = "Convert images, documents, sound and video, one or a whole folder"
    group = "Studios"

    def presets(self):
        return self.store([], "conversion_presets")

    def batch(self, where: Path, kind: str, to: str, quality: str, height: int):
        made, failed = [], []
        names = sorted(p for p in where.iterdir()
                       if p.is_file() and p.suffix.lower() == f".{kind.lstrip('.').lower()}")
        for path in names[:200]:
            try:
                made.append(convert(source(path, ()), to, quality, height))
            except ToolError as error:
                failed.append(f"{path.name}: {error}")
        if not names:
            raise FeatureError("No files of that kind are in the folder.")
        return made, failed

    def tools(self) -> list[Tool]:
        async def convert_file(args: Args) -> str:
            import asyncio

            made = await asyncio.to_thread(
                convert, source(args["path"]), args["to"], args.get("quality", "medium"),
                args.get("height", 0), args.get("output", ""))
            return f"Saved {made}."

        return [Tool("convert_file",
                     "Convert an image, document, table, audio or video file on this computer.",
                     obj(["path", "to"], path={"type": "string"},
                         to={"type": "string", "enum": TARGETS},
                         quality={"type": "string", "enum": list(QUALITY)},
                         height={"type": "integer", "minimum": 0},
                         output={"type": "string"}), Risk.MEDIUM, convert_file)]

    def _fields(self):
        return (field("to", "Format", "select", "png", TARGETS),
                field("quality", "Quality", "select", "medium", list(QUALITY)),
                field("height", "Largest height (0 keeps it)", "number", 0))

    def page(self):
        saved = [*BUILT_IN, *self.presets().load()]
        return [
            form("one", "Convert", field("path", "File", "file"), *self._fields()),
            form("estimate", "Estimate the size", field("path", "File", "file"), *self._fields()),
            form("many", "Convert the folder", field("folder", "Folder", "folder"),
                 field("kind", "Files ending in", "text", "png"), *self._fields()),
            form("preset", "Use preset", field("path", "File", "file"),
                 field("name", "Preset", "select", saved[0]["name"], [p["name"] for p in saved])),
            form("add", "Save preset", field("name", "Name", "text"), *self._fields()),
            items([item(p["name"], f"{p['to']} · {p['quality']} · {p['height']}",
                        button("Remove", "drop", name=p["name"]))
                   for p in self.presets().load()], "No presets of your own yet."),
            note("Nothing is uploaded, and existing files are never replaced."),
        ]

    def _settings(self, args) -> tuple[str, str, int]:
        return (str(args.get("to", "")), str(args.get("quality", "medium")),
                max(0, int(args.get("height") or 0)))

    def act_one(self, args):
        made = convert(source(args.get("path")), *self._settings(args))
        return {"message": "Saved.", "output": f"{made}  ({size(made.stat().st_size)})"}

    def act_estimate(self, args):
        to, quality, height = self._settings(args)
        if to not in TARGETS or quality not in QUALITY:
            raise FeatureError("Choose a format.")
        return {"output": estimate(source(args.get("path")), to, quality, height)}

    def act_many(self, args):
        made, failed = self.batch(folder(args.get("folder")), str(args.get("kind", "")),
                                  *self._settings(args))
        return {"message": f"{len(made)} files converted.",
                "output": "\n".join([*map(str, made), *failed])}

    def act_preset(self, args):
        saved = [*BUILT_IN, *self.presets().load()]
        found = next((p for p in saved if p["name"] == args.get("name")), None)
        if not found:
            raise FeatureError("That preset no longer exists.")
        made = convert(source(args.get("path")), found["to"], found["quality"], found["height"])
        return {"message": "Saved.", "output": str(made)}

    def act_add(self, args):
        name = str(args.get("name", "")).strip()[:40]
        to, quality, height = self._settings(args)
        if not name or to not in TARGETS or quality not in QUALITY:
            raise FeatureError("Give the preset a name.")
        kept = [p for p in self.presets().load() if p["name"] != name]
        self.presets().save([*kept, {"name": name, "to": to, "quality": quality,
                                     "height": height}])

    def act_drop(self, args):
        self.presets().save([p for p in self.presets().load() if p["name"] != args.get("name")])
