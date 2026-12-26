"""Image studio: pictures from words through an engine the user chooses, and local editing.

Generation needs an engine: a Stable Diffusion WebUI on this computer (or its API), or an
online service with an OpenAI-style images address. Editing works without any engine.
"""

import base64
import io
import re
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from PIL import Image, ImageDraw, ImageOps

from memo.features import imaging
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    heading,
    note,
    region,
)
from memo.features.common import folder, fresh, source, target
from memo.tools.base import Args, Risk, Tool, obj

ENGINES = ["Stable Diffusion WebUI", "OpenAI-compatible"]
PURPOSES = {"Picture": (768, 768), "Icon": (512, 512), "Wallpaper": (1280, 720),
            "Advertisement": (1024, 1024)}
BATCH = ["Resize", "Convert to PNG", "Convert to JPG", "Grayscale", "Rotate right",
         "Watermark", "Remove background"]
MAX_BATCH = 200
MAX_DOWNLOAD = 40_000_000


class Engine:
    def __init__(self, settings: dict, transport=None) -> None:
        self.settings, self.transport = settings, transport

    @property
    def webui(self) -> bool:
        return self.settings["engine"] == ENGINES[0]

    def call(self, method: str, path: str, body: dict | None = None) -> dict:
        url = self.settings["url"].rstrip("/")
        if urlsplit(url).scheme not in ("http", "https"):
            raise FeatureError("Give the address of the image engine first.")
        headers = {}
        if key := self.settings.get("key"):
            headers["Authorization"] = f"Bearer {key}"
        try:
            with httpx.Client(transport=self.transport, timeout=600) as client:
                reply = client.request(method, url + path, json=body, headers=headers)
                reply.raise_for_status()
                return reply.json() if reply.content else {}
        except (httpx.HTTPError, ValueError) as error:
            raise FeatureError(f"The image engine failed: {str(error)[:200]}") from error

    def picture(self, data: str) -> Image.Image:
        try:
            raw = base64.b64decode(data.split(",", 1)[-1])
            if len(raw) > MAX_DOWNLOAD:
                raise ValueError
            return Image.open(io.BytesIO(raw)).convert("RGBA")
        except (ValueError, OSError) as error:
            raise FeatureError("The engine did not send a picture.") from error

    def generate(self, prompt: str, width: int, height: int, avoid: str = "") -> Image.Image:
        if self.webui:
            found = self.call("POST", "/sdapi/v1/txt2img", {
                "prompt": prompt, "negative_prompt": avoid, "width": width, "height": height,
                "steps": 25})
            return self.picture((found.get("images") or [""])[0])
        shape = "1024x1024" if width == height else "1536x1024" if width > height \
            else "1024x1536"
        found = self.call("POST", "/images/generations", {
            "model": self.settings.get("model") or "gpt-image-1", "prompt": prompt,
            "size": shape, "n": 1})
        data = (found.get("data") or [{}])[0]
        if not data.get("b64_json"):
            raise FeatureError("The engine did not send a picture.")
        return self.picture(data["b64_json"])

    def inpaint(self, picture: Image.Image, mask: Image.Image, prompt: str) -> Image.Image:
        found = self.call("POST", "/sdapi/v1/img2img", {
            "init_images": [base64.b64encode(imaging.png(picture)).decode()],
            "mask": base64.b64encode(imaging.png(mask)).decode(), "prompt": prompt,
            "denoising_strength": 0.85, "inpainting_fill": 1, "width": picture.width,
            "height": picture.height, "steps": 30})
        return self.picture((found.get("images") or [""])[0])

    def models(self) -> list[str]:
        if not self.webui:
            return [m["id"] for m in self.call("GET", "/models").get("data", [])]
        return [m["title"] for m in self.call("GET", "/sdapi/v1/sd-models")]


class ImageStudio(Feature):
    id = "images"
    title = "Image studio"
    summary = "Make pictures from words and edit them: background, size, objects, batches"
    group = "Studios"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.current = None  # the picture being edited
        self.history: list = []
        self.name = "picture.png"
        self.models: list[str] = []
        self.memory = ""

    def data(self):
        return self.store({"engine": ENGINES[0], "url": "http://127.0.0.1:7860", "key": "",
                           "model": ""})

    def engine(self) -> Engine:
        return Engine(self.data().load())

    @property
    def output(self):
        found = self.hub.data_dir / "data" / "images"
        found.mkdir(parents=True, exist_ok=True)
        return found

    def need(self):
        if self.current is None:
            raise FeatureError("Open or make a picture first.")
        return self.current

    def put(self, picture, name: str = "") -> None:
        if self.current is not None:
            self.history = [*self.history, self.current][-5:]
        self.current = picture
        self.name = name or self.name

    def make(self, prompt: str, purpose: str = "Picture", avoid: str = ""):
        prompt = prompt.strip()[:2000]
        if not prompt:
            raise FeatureError("Describe the picture first.")
        width, height = PURPOSES.get(purpose, PURPOSES["Picture"])
        extra = {"Icon": ", flat app icon, centered, simple shapes",
                 "Wallpaper": ", wallpaper, wide composition",
                 "Advertisement": ", advertising poster, clean space for text"}.get(purpose, "")
        return self.engine().generate(prompt + extra, width, height, avoid)

    def tools(self) -> list[Tool]:
        async def make_image(args: Args) -> str:
            import asyncio

            picture = await asyncio.to_thread(self.make, args["prompt"],
                                              args.get("purpose", "Picture"))
            path = fresh(self.output / "picture.png")
            imaging.save(picture, path)
            return f"Saved the picture to {path}."

        async def edit_image(args: Args) -> str:
            import asyncio

            path = source(args["path"], imaging.KINDS)
            picture = await asyncio.to_thread(self.apply, imaging.load(path), args["change"],
                                              args.get("value", ""))
            ending = ".jpg" if args["change"] == "Convert to JPG" else ".png"
            goal = target("", path.with_name(f"{path.stem} edited{ending}"))
            imaging.save(picture, goal)
            return f"Saved the edited picture to {goal}."

        word = {"type": "string"}
        return [
            Tool("make_image", "Make a picture from a description with the image engine.",
                 obj(["prompt"], prompt=word,
                     purpose={"type": "string", "enum": list(PURPOSES)}), Risk.MEDIUM,
                 make_image),
            Tool("edit_image", "Change a picture and save a copy. Value: the width for "
                 "Resize, the text for Watermark.",
                 obj(["path", "change"], path=word,
                     change={"type": "string", "enum": [*BATCH, "Upscale"]}, value=word),
                 Risk.MEDIUM, edit_image),
        ]

    def apply(self, picture, change: str, value: str = ""):
        if change == "Resize":
            width = int(value or 1280)
            if not 16 <= width <= 8000:
                raise FeatureError("The width must be between 16 and 8000.")
            height = max(1, round(picture.height * width / picture.width))
            return picture.resize((width, height), Image.Resampling.LANCZOS)
        if change in ("Convert to PNG", "Convert to JPG"):
            return picture
        if change == "Grayscale":
            alpha = picture.split()[3]
            gray = ImageOps.grayscale(picture).convert("RGBA")
            gray.putalpha(alpha)
            return gray
        if change == "Rotate right":
            return picture.rotate(-90, expand=True)
        if change == "Upscale":
            return imaging.upscale(picture, int(value or 2))
        if change == "Remove background":
            return imaging.replace_background(picture, None)
        if change == "Watermark":
            words = str(value).strip()[:100]
            if not words:
                raise FeatureError("Write the watermark text.")
            layer = Image.new("RGBA", picture.size, (0, 0, 0, 0))
            pen = ImageDraw.Draw(layer)
            face = imaging.font(max(14, picture.width // 25))
            pen.text((picture.width - 16, picture.height - 16), words, font=face, anchor="rd",
                     fill=(255, 255, 255, 170), stroke_width=1, stroke_fill=(0, 0, 0, 120),
                     **imaging.direction(words))
            return Image.alpha_composite(picture, layer)
        raise FeatureError("That is not available.")

    def page(self):
        saved = self.data().load()
        blocks = [
            form("make", "Make picture",
                 field("prompt", "Describe the picture", "textarea"),
                 field("purpose", "Use", "select", "Picture", list(PURPOSES)),
                 field("avoid", "What to leave out", "text")),
            form("open", "Open", field("path", "Picture file", "file")),
        ]
        if self.current is not None:
            src = "data:image/png;base64," + base64.b64encode(
                imaging.png(self.current, 900)).decode()
            blocks += [
                region(src, "erase", "Drag over an object to remove it"),
                note(f"{self.current.width} × {self.current.height}"),
                buttons(button("Undo", "undo"), button("Upscale 2×", "upscale"),
                        button("Remove background", "cut")),
                form("background", "Change background",
                     field("color", "Color", "text", "#ffffff"),
                     field("path", "Or a picture behind", "file"),
                     field("tolerance", "How close colors must be (0-100)", "number", 32)),
                form("redraw", "Redraw with the engine",
                     field("prompt", "What should be in the marked area", "text"),
                     field("area", "Area (left,top,right,bottom in %)", "text")),
                form("save", "Save", field("path", "File name", "text",
                                           f"{self.name.rsplit('.', 1)[0]}.png")),
            ]
        blocks += [
            heading("Many pictures at once"),
            form("batch", "Run", field("folder", "Folder", "folder"),
                 field("change", "Change", "select", BATCH[0], BATCH),
                 field("value", "Width or watermark text", "text")),
            heading("Engine and models"),
            form("engine", "Save",
                 field("engine", "Engine", "select", saved["engine"], ENGINES),
                 field("url", "Address", "text", saved["url"]),
                 field("key", "API key (kept on this computer)", "password"),
                 field("model", "Model", "select" if self.models else "text", saved["model"],
                       self.models or None)),
            buttons(button("List models", "models"), button("Memory of the engine", "vram"),
                    button("Unload the model", "unload")),
        ]
        if self.memory:
            blocks.append(note(self.memory))
        if imaging.features.check("raqm") is False:
            blocks.append(note("Persian text in pictures needs libraqm on this system."))
        return blocks

    def act_make(self, args):
        picture = self.make(str(args.get("prompt", "")), str(args.get("purpose", "Picture")),
                            str(args.get("avoid", "")))
        self.put(picture, "picture.png")
        path = fresh(self.output / "picture.png")
        imaging.save(picture, path)
        if args.get("purpose") == "Icon":
            imaging.save(picture, fresh(path.with_suffix(".ico")))
        return {"message": "Saved.", "output": str(path)}

    def act_open(self, args):
        path = source(args.get("path"), imaging.KINDS)
        picture = imaging.load(path)
        self.current, self.history = None, []
        self.put(picture, path.name)

    def act_undo(self, _):
        if not self.history:
            raise FeatureError("Nothing to undo.")
        self.current = self.history.pop()

    def act_upscale(self, _):
        self.put(imaging.upscale(self.need(), 2))

    def act_cut(self, _):
        self.put(imaging.replace_background(self.need(), None))

    def act_background(self, args):
        behind = str(args.get("color", "")).strip() or None
        if args.get("path"):
            behind = imaging.load(source(args["path"], imaging.KINDS))
        tolerance = max(0, min(100, int(args.get("tolerance") or 32)))
        self.put(imaging.replace_background(self.need(), behind, tolerance))

    def _box(self, area) -> tuple[int, int, int, int]:
        """Fractions of the picture (from the drag) as pixels."""
        picture = self.need()
        try:
            left, top, right, bottom = (float(v) for v in area)
        except (TypeError, ValueError):
            raise FeatureError("Mark the area to remove.") from None
        return (int(left * picture.width), int(top * picture.height),
                round(right * picture.width), round(bottom * picture.height))

    def act_erase(self, args):
        self.put(imaging.erase(self.need(), self._box(args.get("area"))))

    def act_redraw(self, args):
        picture, engine = self.need(), self.engine()
        if not engine.webui:
            raise FeatureError("Redrawing an area needs the Stable Diffusion WebUI.")
        numbers = [float(n) / 100 for n in re.findall(r"\d+(?:\.\d+)?", str(args.get("area")))]
        if len(numbers) != 4:
            raise FeatureError("Mark the area to remove.")
        mask = Image.new("L", picture.size, 0)
        ImageDraw.Draw(mask).rectangle(self._box(numbers), fill=255)
        self.put(engine.inpaint(picture, mask, str(args.get("prompt", ""))[:1000]))

    def act_save(self, args):
        picture = self.need()
        path = target(args.get("path"), Path.home() / "picture.png")
        imaging.save(picture, path)
        return {"message": "Saved.", "output": str(path)}

    def act_batch(self, args):
        root = folder(args.get("folder"))
        change, value = str(args.get("change", "")), str(args.get("value", ""))
        if change not in BATCH:
            raise FeatureError("That is not available.")
        found = [p for p in sorted(root.iterdir())
                 if p.is_file() and not p.is_symlink() and p.suffix.lower() in imaging.KINDS]
        if not found:
            raise FeatureError("There are no pictures in that folder.")
        goal = fresh(root / "edited")
        goal.mkdir()
        done, failed = 0, []
        for path in found[:MAX_BATCH]:
            try:
                picture = self.apply(imaging.load(path), change, value)
                ending = {"Convert to JPG": ".jpg", "Convert to PNG": ".png",
                          "Remove background": ".png"}.get(change, path.suffix.lower())
                imaging.save(picture, fresh(goal / (path.stem + ending)))
                done += 1
            except (FeatureError, OSError, ValueError) as error:
                failed.append(f"{path.name}: {error}")
        return {"message": f"{done} pictures changed.",
                "output": "\n".join([str(goal), *failed])}

    def act_engine(self, args):
        engine = str(args.get("engine", ""))
        url = str(args.get("url", "")).strip()
        if engine not in ENGINES or urlsplit(url).scheme not in ("http", "https"):
            raise FeatureError("The address must start with http:// or https://.")
        old = self.data().load()
        # A key stays with the address it was given for.
        key = str(args.get("key", "")) or (old["key"] if old["url"] == url else "")
        self.data().save({"engine": engine, "url": url, "key": key,
                          "model": str(args.get("model", ""))})
        self.data().path.chmod(0o600)
        self.models = []
        return "Saved."

    def act_models(self, _):
        self.models = self.engine().models()
        saved = self.data().load()
        if saved["model"] not in self.models and self.models:
            self.data().save({**saved, "model": self.models[0]})
        elif saved["model"] and self.engine().webui:
            self.engine().call("POST", "/sdapi/v1/options",
                               {"sd_model_checkpoint": saved["model"]})

    def act_vram(self, _):
        if not self.engine().webui:
            raise FeatureError("This needs the Stable Diffusion WebUI.")
        cuda = self.engine().call("GET", "/sdapi/v1/memory").get("cuda", {}).get("system", {})
        used, total = cuda.get("used", 0) / 1e9, cuda.get("total", 0) / 1e9
        self.memory = f"GPU: {used:.1f} / {total:.1f} GB" if total else "GPU: —"

    def act_unload(self, _):
        if not self.engine().webui:
            raise FeatureError("This needs the Stable Diffusion WebUI.")
        self.engine().call("POST", "/sdapi/v1/unload-checkpoint")
        return "Done."
