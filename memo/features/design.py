"""Design assistant: posters, banners, covers and social pictures from a few words.

A design is plain data (size, background and elements), so it can be edited, varied, kept
as a template and written out as PNG, PDF or SVG on this computer.
"""

import base64
import colorsys
import copy
import html
from pathlib import Path

from PIL import Image, ImageDraw

from memo.features import imaging
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    heading,
    image,
    item,
    items,
)
from memo.features.common import fresh, json_in, source, target
from memo.features.textactions import DATA_RULE
from memo.tools.base import Args, Risk, Tool, obj

SIZES = {"Poster": (1080, 1350), "Banner": (1500, 500), "Cover": (1640, 856),
         "Social post": (1080, 1080), "Story": (1080, 1920)}
LAYOUTS = ["Centered", "Side aligned", "Bottom band"]
FONTS = {"Vazirmatn": imaging.FONT, "Google Sans": imaging.FONT.with_name("GoogleSans.woff2")}


def rgb(color: str) -> tuple[int, int, int]:
    from PIL import ImageColor

    try:
        return ImageColor.getrgb(color)[:3]
    except ValueError as error:
        raise FeatureError("Write a color like #ffffff or white.") from error


def hex_of(hue: float, light: float, strength: float) -> str:
    parts = colorsys.hls_to_rgb(hue % 1, light, strength)
    return "#" + "".join(f"{round(p * 255):02x}" for p in parts)


def readable_on(color: str) -> str:
    """Black or white, whichever can be read on the color."""
    def linear(part):
        part /= 255
        return part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4

    r, g, b = (linear(p) for p in rgb(color))
    return "#111111" if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.2 else "#ffffff"


def palettes(base: str) -> list[dict]:
    """Color sets that go with one color: {name, background, background2, accent, text}."""
    r, g, b = (p / 255 for p in rgb(base))
    hue, _, strength = colorsys.rgb_to_hls(r, g, b)
    strength = max(strength, 0.45)
    made = [
        ("Deep", hex_of(hue, 0.18, strength), hex_of(hue + 0.08, 0.3, strength),
         hex_of(hue + 0.5, 0.62, 0.8)),
        ("Bright", hex_of(hue, 0.55, strength), hex_of(hue - 0.08, 0.45, strength),
         hex_of(hue + 0.5, 0.2, strength)),
        ("Soft", hex_of(hue, 0.93, 0.5), hex_of(hue + 0.05, 0.86, 0.5),
         hex_of(hue, 0.38, strength)),
        ("Contrast", "#111318", "#1d2029", hex_of(hue, 0.6, strength)),
    ]
    return [{"name": name, "background": a, "background2": b2, "accent": accent,
             "text": readable_on(a)} for name, a, b2, accent in made]


def arrange(design: dict, layout: str) -> dict:
    """Place the texts with even spacing and margins."""
    design = copy.deepcopy(design)
    design["layout"] = layout
    width, height = design["width"], design["height"]
    texts = [e for e in design["elements"] if e["type"] == "text"]
    unit = min(height, width * 0.9)
    for number, element in enumerate(texts):
        element["size"] = round(unit * (0.11, 0.05, 0.042)[min(number, 2)])
    gap = unit * 0.05
    total = sum(e["size"] * 1.3 for e in texts) + gap * max(0, len(texts) - 1)
    top = {"Bottom band": height - total - height * 0.07}.get(layout, (height - total) / 2)
    anchor = "middle"
    x = width / 2
    if layout == "Side aligned":
        rtl = any(imaging.RTL_TEXT.search(e["text"]) for e in texts)
        anchor, x = ("end", width * 0.92) if rtl else ("start", width * 0.08)
    for element in texts:
        element.update(x=round(x), y=round(top + element["size"] * 0.65), anchor=anchor)
        top += element["size"] * 1.3 + gap
    design["elements"] = [e for e in design["elements"] if e.get("role") != "band"]
    if layout == "Bottom band":
        first = min((e["y"] - e["size"] for e in texts), default=height * 0.7)
        design["elements"].insert(0, {
            "type": "box", "role": "band", "x": 0, "y": round(first), "width": width,
            "height": round(height - first), "color": design["background2"], "text": ""})
    return design


def create(kind: str, title: str, subtitle: str, action: str, palette: dict,
           layout: str = "Centered", font: str = "Vazirmatn") -> dict:
    width, height = SIZES.get(kind, SIZES["Social post"])
    elements = [{"type": "text", "role": role, "text": words.strip()[:200],
                 "color": palette["text"] if role != "action" else palette["accent"],
                 "x": 0, "y": 0, "size": 20, "anchor": "middle"}
                for role, words in (("title", title), ("subtitle", subtitle),
                                    ("action", action)) if words.strip()]
    if not elements:
        raise FeatureError("Write at least a title.")
    design = {"kind": kind, "width": width, "height": height, "font": font,
              "background": palette["background"], "background2": palette["background2"],
              "accent": palette["accent"], "picture": "", "elements": elements}
    return arrange(design, layout)


def fitted(words: str, size: int, room: float, font: Path):
    """The font, made smaller until the line fits."""
    from PIL import ImageFont

    face = ImageFont.truetype(str(font), size)
    length = face.getlength(words, **imaging.direction(words))
    return ImageFont.truetype(str(font), max(8, int(size * room / length))) \
        if length > room else face


def room_for(design: dict, element: dict) -> float:
    width, x = design["width"], element["x"]
    anchor = element.get("anchor", "middle")
    free = {"start": width - x, "end": x}.get(anchor, 2 * min(x, width - x))
    return max(40, free - width * 0.04)


def render(design: dict) -> Image.Image:
    size = (design["width"], design["height"])
    if design.get("picture"):
        from PIL import ImageOps

        picture = ImageOps.fit(imaging.load(source(design["picture"], imaging.KINDS)), size)
        shade = imaging.gradient(size, design["background"], design["background2"])
        shade.putalpha(150)
        canvas = Image.alpha_composite(picture, shade)
    else:
        canvas = imaging.gradient(size, design["background"], design["background2"])
    pen = ImageDraw.Draw(canvas)
    font = FONTS.get(design.get("font"), imaging.FONT)
    for element in design["elements"]:
        x, y, color = element["x"], element["y"], rgb(element["color"])
        if element["type"] == "box":
            pen.rectangle((x, y, x + element["width"], y + element["height"]), color)
        elif element["type"] == "circle":
            radius = element["width"] / 2
            pen.ellipse((x - radius, y - radius, x + radius, y + radius), color)
        else:
            words = element["text"]
            # Persian needs a font that has its letters.
            chosen = imaging.FONT if imaging.RTL_TEXT.search(words) else font
            face = fitted(words, element["size"], room_for(design, element), chosen)
            anchor = {"start": "lm", "end": "rm"}.get(element.get("anchor"), "mm")
            pen.text((x, y), words, color, face, anchor=anchor, **imaging.direction(words))
    return canvas


def svg(design: dict) -> str:
    width, height = design["width"], design["height"]
    faces = "".join(
        f"@font-face{{font-family:'{name}';src:url(data:font/woff2;base64,"
        f"{base64.b64encode(path.read_bytes()).decode()})}}" for name, path in FONTS.items()
        if name in (design.get("font"), "Vazirmatn"))
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">', f"<style>{faces}</style>",
        '<linearGradient id="b" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{design["background"]}"/>'
        f'<stop offset="1" stop-color="{design["background2"]}"/></linearGradient>',
        f'<rect width="{width}" height="{height}" fill="url(#b)"/>']
    if design.get("picture"):
        data = base64.b64encode(imaging.png(imaging.load(
            source(design["picture"], imaging.KINDS)), 2000)).decode()
        parts.append(f'<image href="data:image/png;base64,{data}" width="{width}" '
                     f'height="{height}" preserveAspectRatio="xMidYMid slice" opacity="0.4"/>')
    for element in design["elements"]:
        x, y, color = element["x"], element["y"], element["color"]
        if element["type"] == "box":
            parts.append(f'<rect x="{x}" y="{y}" width="{element["width"]}" '
                         f'height="{element["height"]}" fill="{color}"/>')
        elif element["type"] == "circle":
            parts.append(f'<circle cx="{x}" cy="{y}" r="{element["width"] / 2}" fill="{color}"/>')
        else:
            words = element["text"]
            rtl = bool(imaging.RTL_TEXT.search(words))
            anchor = element.get("anchor", "middle")
            if rtl:  # in right-to-left text, "start" is the right end
                anchor = {"start": "end", "end": "start"}.get(anchor, anchor)
            family = "Vazirmatn" if rtl else design.get("font", "Vazirmatn")
            size = fitted(words, element["size"], room_for(design, element),
                          FONTS.get(family, imaging.FONT)).size
            turn = ' direction="rtl"' if rtl else ""
            parts.append(
                f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                f'font-family="\'{family}\', sans-serif" text-anchor="{anchor}" '
                f'dominant-baseline="central"{turn}>'
                f"{html.escape(words)}</text>")
    return "".join(parts) + "</svg>"


def export(design: dict, path: Path) -> None:
    if path.suffix.lower() == ".svg":
        path.write_text(svg(design), "utf-8")
    elif path.suffix.lower() in (".png", ".pdf", ".jpg", ".jpeg"):
        imaging.save(render(design), path)
    else:
        raise FeatureError("Choose PNG, SVG or PDF.")


def variants(design: dict) -> list[dict]:
    """Other colors and arrangements of the same words."""
    found = []
    for number, palette in enumerate(palettes(design["accent"])):
        other = copy.deepcopy(design)
        other.update(background=palette["background"], background2=palette["background2"],
                     accent=palette["accent"], palette=palette["name"])
        for element in other["elements"]:
            if element["type"] == "text":
                element["color"] = palette["accent"] if element.get("role") == "action" \
                    else palette["text"]
        found.append(arrange(other, LAYOUTS[number % len(LAYOUTS)]))
    return found


class Design(Feature):
    id = "design"
    title = "Design assistant"
    summary = "Posters, banners, covers and social pictures, editable, with your templates"
    group = "Studios"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.design: dict | None = None
        self.others: list[dict] = []

    def templates(self):
        return self.store({}, "design-templates")

    @property
    def output(self) -> Path:
        found = self.hub.data_dir / "data" / "designs"
        found.mkdir(parents=True, exist_ok=True)
        return found

    def need(self) -> dict:
        if not self.design:
            raise FeatureError("Make a design first.")
        return self.design

    def describe(self, request: str) -> dict:
        """Words and a color for a design, from the model."""
        found = json_in(self.hub.ask(
            "Write the texts of a graphic design for the request, in its language. Answer "
            'with JSON only: {"title": "", "subtitle": "", "action": "", "color": "#rrggbb"}. '
            + DATA_RULE, request[:1500]), dict)
        if not isinstance(found, dict) or not found.get("title"):
            raise FeatureError("The model did not suggest a design.")
        return {k: str(found.get(k, "")) for k in ("title", "subtitle", "action", "color")}

    def tools(self) -> list[Tool]:
        async def make_design(args: Args) -> str:
            palette = palettes(args.get("color") or "#7c6cff")[0]
            made = create(args.get("kind", "Social post"), args["title"],
                          args.get("subtitle", ""), args.get("action", ""), palette)
            path = fresh(self.output / "design.png")
            export(made, path)
            self.design = made
            return f"Saved the design to {path}. It can be edited on the Design page."

        word = {"type": "string"}
        return [Tool("make_design", "Make a poster, banner, cover or social post picture.",
                     obj(["title"], title=word, subtitle=word, action=word, color=word,
                         kind={"type": "string", "enum": list(SIZES)}), Risk.MEDIUM,
                     make_design)]

    def page(self):
        blocks = [form(
            "make", "Make design",
            field("kind", "Kind", "select", "Social post", list(SIZES)),
            field("request", "Describe it (the model writes the texts)", "textarea"),
            field("title", "Title", "text"), field("subtitle", "Subtitle", "text"),
            field("action", "Button or footer text", "text"),
            field("color", "Main color", "text", "#7c6cff"),
            field("font", "Font", "select", "Vazirmatn", list(FONTS)),
            field("picture", "Background picture", "file"))]
        design = self.design
        if design:
            src = "data:image/png;base64," + base64.b64encode(
                imaging.png(render(design), 800)).decode()
            blocks += [image(src, design["kind"]),
                       buttons(*(button(name, "layout", layout=name) for name in LAYOUTS),
                               button("Other versions", "vary"))]
            for number, other in enumerate(self.others):
                small = base64.b64encode(imaging.png(render(other), 300)).decode()
                blocks += [image("data:image/png;base64," + small, other["palette"]),
                           buttons(button("Use this version", "pick", number=number))]
            blocks.append(heading("Elements"))
            for number, element in enumerate(design["elements"]):
                if element.get("role") == "band":
                    continue
                blocks.append(form(
                    "edit", "Change",
                    field("text", "Text", "text", element["text"]),
                    field("size", "Size", "number", element.get("size") or element["width"]),
                    field("color", "Color", "text", element["color"]),
                    field("x", "Across (%)", "number",
                          round(element["x"] * 100 / design["width"])),
                    field("y", "Down (%)", "number",
                          round(element["y"] * 100 / design["height"])),
                    field("remove", "Remove this element", "check", False), number=number))
            blocks += [
                buttons(button("Add text", "add", type="text"),
                        button("Add circle", "add", type="circle"),
                        button("Add box", "add", type="box")),
                form("export", "Save",
                     field("path", "File name (.png, .svg or .pdf)", "text", "design.png")),
                form("keep", "Keep as template", field("name", "Name", "text")),
            ]
        blocks += [heading("My templates"), items(
            [item(name, found["kind"], button("Open", "open", name=name),
                  button("Remove", "drop", "Delete this?", name=name))
             for name, found in self.templates().load().items()], "No templates yet.")]
        return blocks

    def act_make(self, args):
        texts = {k: str(args.get(k, "")).strip() for k in ("title", "subtitle", "action")}
        color = str(args.get("color", "")).strip() or "#7c6cff"
        request = str(args.get("request", "")).strip()
        if request and not texts["title"]:
            found = self.describe(request)
            color = found.pop("color") or color
            texts = found
        made = create(str(args.get("kind", "")), texts["title"], texts["subtitle"],
                      texts["action"], palettes(color)[0],
                      font=str(args.get("font", "Vazirmatn")))
        if args.get("picture"):
            made["picture"] = str(source(args["picture"], imaging.KINDS))
        self.design, self.others = made, []

    def act_layout(self, args):
        layout = str(args.get("layout", ""))
        if layout not in LAYOUTS:
            raise FeatureError("That is not available.")
        self.design = arrange(self.need(), layout)

    def act_vary(self, _):
        self.others = variants(self.need())

    def act_pick(self, args):
        number = int(args.get("number", -1))
        if not 0 <= number < len(self.others):
            raise FeatureError("It is no longer there.")
        self.design, self.others = self.others[number], []

    def act_edit(self, args):
        design = copy.deepcopy(self.need())
        number = int(args.get("number", -1))
        if not 0 <= number < len(design["elements"]):
            raise FeatureError("It is no longer there.")
        if args.get("remove"):
            del design["elements"][number]
        else:
            element = design["elements"][number]
            color = str(args.get("color", element["color"]))
            rgb(color)
            size = max(8, min(2000, int(args.get("size") or 40)))
            element.update(color=color, text=str(args.get("text", ""))[:200],
                           x=round(float(args.get("x") or 0) / 100 * design["width"]),
                           y=round(float(args.get("y") or 0) / 100 * design["height"]))
            element["size" if element["type"] == "text" else "width"] = size
        self.design, self.others = design, []

    def act_add(self, args):
        design = copy.deepcopy(self.need())
        kind = str(args.get("type", ""))
        if kind not in ("text", "circle", "box") or len(design["elements"]) >= 40:
            raise FeatureError("That is not available.")
        width, height = design["width"], design["height"]
        element = {"type": kind, "text": "Text" if kind == "text" else "", "x": width // 2,
                   "y": height // 5, "color": design["accent"]}
        if kind == "text":
            element.update(size=height // 20, anchor="middle")
        else:
            element.update(width=width // 8, height=height // 20)
        # Shapes go behind the words.
        design["elements"].insert(len(design["elements"]) if kind == "text" else 0, element)
        self.design = design

    def act_export(self, args):
        path = target(args.get("path"), Path.home() / "design.png")
        export(self.need(), path)
        return {"message": "Saved.", "output": str(path)}

    def act_keep(self, args):
        name = " ".join(str(args.get("name", "")).split())[:60]
        if not name:
            raise FeatureError("Give it a name.")
        store = self.templates()
        store.save({**store.load(), name: self.need()})
        return "Saved."

    def act_open(self, args):
        found = self.templates().load().get(str(args.get("name", "")))
        if not found:
            raise FeatureError("It is no longer there.")
        self.design, self.others = found, []

    def act_drop(self, args):
        store = self.templates()
        found = store.load()
        found.pop(str(args.get("name", "")), None)
        store.save(found)
