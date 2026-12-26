"""Picture work shared by the image studio and the design assistant. All of it is local."""

import io
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps, features

from memo.features.base import FeatureError

FONT = Path(__file__).resolve().parent.parent / "ui" / "fonts" / "Vazirmatn.woff2"
KINDS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tiff")
MAX_PIXELS = 40_000_000
RTL_TEXT = re.compile(r"[\u0590-\u08ff]")


def load(path: Path) -> Image.Image:
    try:
        picture = Image.open(path)
        if picture.width * picture.height > MAX_PIXELS:
            raise FeatureError("That picture is too large.")
        return ImageOps.exif_transpose(picture).convert("RGBA")
    except (OSError, Image.DecompressionBombError) as error:
        raise FeatureError("That is not a picture MeMo can read.") from error


def save(picture: Image.Image, path: Path) -> None:
    kind = path.suffix.lower()
    if kind not in (*KINDS, ".ico", ".pdf"):
        raise FeatureError("Choose PNG, JPG, WEBP, ICO or PDF.")
    if kind in (".jpg", ".jpeg", ".bmp", ".pdf"):
        flat = Image.new("RGB", picture.size, "white")
        flat.paste(picture, mask=picture.convert("RGBA").split()[3])
        picture = flat
    options = {"sizes": [(s, s) for s in (16, 32, 48, 64, 128, 256)]} if kind == ".ico" else {}
    picture.save(path, **options)


def png(picture: Image.Image, limit: int = 0) -> bytes:
    if limit:
        picture = picture.copy()
        picture.thumbnail((limit, limit))
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT), max(6, int(size)))


def direction(words: str) -> dict:
    """Right-to-left shaping for Persian, where the text engine supports it."""
    if not features.check("raqm"):
        return {}
    return {"direction": "rtl" if RTL_TEXT.search(words) else "ltr"}


def background_mask(picture: Image.Image, tolerance: int = 32) -> Image.Image:
    """White where the background is: what is connected to the edges and has their color.

    Works for plain or evenly colored backgrounds; a busy scene needs an AI engine.
    """
    small = picture.convert("RGB")
    small.thumbnail((600, 600))
    pixels = np.asarray(small, dtype=np.int16)
    edge = np.concatenate([pixels[0], pixels[-1], pixels[:, 0], pixels[:, -1]])
    color = np.median(edge, axis=0)
    close = np.abs(pixels - color).max(axis=2) <= tolerance
    found = np.zeros_like(close)
    found[0], found[-1] = close[0], close[-1]
    found[:, 0], found[:, -1] = close[:, 0], close[:, -1]
    while True:  # grow from the edges through similar pixels
        grown = found.copy()
        grown[1:] |= found[:-1]
        grown[:-1] |= found[1:]
        grown[:, 1:] |= found[:, :-1]
        grown[:, :-1] |= found[:, 1:]
        grown &= close
        if np.array_equal(grown, found):
            break
        found = grown
    mask = Image.fromarray((found * 255).astype(np.uint8))
    return mask.resize(picture.size).filter(ImageFilter.GaussianBlur(1))


def replace_background(picture: Image.Image, behind, tolerance: int = 32) -> Image.Image:
    """behind: None for transparent, a color, or another picture."""
    mask = background_mask(picture, tolerance)
    cut = picture.copy()
    cut.putalpha(ImageChops.subtract(picture.split()[3], mask))
    if behind is None:
        return cut
    if isinstance(behind, Image.Image):
        base = ImageOps.fit(behind.convert("RGBA"), picture.size)
    else:
        try:
            base = Image.new("RGBA", picture.size, behind)
        except ValueError as error:
            raise FeatureError("Write a color like #ffffff or white.") from error
    return Image.alpha_composite(base, cut)


def upscale(picture: Image.Image, factor: int) -> Image.Image:
    factor = max(2, min(4, factor))
    size = (picture.width * factor, picture.height * factor)
    if size[0] * size[1] > MAX_PIXELS:
        raise FeatureError("The result would be too large.")
    return picture.resize(size, Image.Resampling.LANCZOS).filter(
        ImageFilter.UnsharpMask(radius=2, percent=80, threshold=2))


def erase(picture: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    """Fill a rectangle from what surrounds it (small objects on calm surroundings)."""
    left, top, right, bottom = box
    left, top = max(0, left), max(0, top)
    right, bottom = min(picture.width, right), min(picture.height, bottom)
    if right - left < 2 or bottom - top < 2:
        raise FeatureError("Mark the area to remove.")
    pad = 4
    area = (max(0, left - pad), max(0, top - pad), min(picture.width, right + pad),
            min(picture.height, bottom + pad))
    part = picture.crop(area)
    # Solve on a small copy first, so that large holes fill too.
    scale = max(1, max(part.size) // 120)
    small = part.resize((max(3, part.width // scale), max(3, part.height // scale)))
    values = np.asarray(small, dtype=np.float32)
    hole = np.zeros(values.shape[:2], bool)
    hole[max(0, (top - area[1]) // scale):-(-(bottom - area[1]) // scale),
         max(0, (left - area[0]) // scale):-(-(right - area[0]) // scale)] = True
    if hole.all():
        raise FeatureError("Leave something around the marked area.")
    values[hole] = values[~hole].mean(axis=0)
    for _ in range(600):
        padded = np.pad(values, ((1, 1), (1, 1), (0, 0)), mode="edge")
        mean = (padded[:-2, 1:-1] + padded[2:, 1:-1] + padded[1:-1, :-2] + padded[1:-1, 2:]) / 4
        values[hole] = mean[hole]
    filled = Image.fromarray(values.clip(0, 255).astype(np.uint8), "RGBA").resize(part.size)
    result = picture.copy()
    inner = (left - area[0], top - area[1], right - area[0], bottom - area[1])
    mask = Image.new("L", part.size, 0)
    ImageDraw.Draw(mask).rectangle((inner[0], inner[1], inner[2] - 1, inner[3] - 1), fill=255)
    result.paste(filled, area[:2], mask)
    return result


def gradient(size: tuple[int, int], first: str, second: str) -> Image.Image:
    """A diagonal blend of two colors."""
    try:
        a = np.array(Image.new("RGBA", (1, 1), first))[0, 0].astype(np.float32)
        b = np.array(Image.new("RGBA", (1, 1), second))[0, 0].astype(np.float32)
    except ValueError as error:
        raise FeatureError("Write a color like #ffffff or white.") from error
    width, height = size
    across = np.linspace(0, 1, width, dtype=np.float32)
    down = np.linspace(0, 1, height, dtype=np.float32)
    mix = (across[None, :] + down[:, None]) / 2
    return Image.fromarray((a + (b - a) * mix[..., None]).astype(np.uint8), "RGBA")
