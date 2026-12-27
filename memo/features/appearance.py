"""Theme styles and effects, theme packs, contrast, scale and the window's shortcuts."""

import json
import re
from pathlib import Path

from memo.features.base import Feature, FeatureError, button, field, form, item, items, note
from memo.system import hotkeys

# name -> accent, second colour, corner radius, blur px, panel solidity %, glow px, shadow %
THEMES = {
    "default": ("#7c6cff", "#22d3ee", 18, 12, 70, 0, 40),
    "glass": ("#8b7bff", "#67e8f9", 22, 24, 45, 8, 45),
    "minimal": ("#94a3b8", "#94a3b8", 8, 0, 100, 0, 0),
    "neon": ("#f0abfc", "#22d3ee", 14, 10, 65, 24, 60),
    "fluent": ("#4f9cf9", "#60cdff", 8, 30, 75, 0, 30),
}
RANGES = {"radius": (0, 32), "blur": (0, 40), "solid": (30, 100), "glow": (0, 40),
          "shadow": (0, 100), "scale": (80, 200)}
BACKGROUNDS = ["none", "aurora", "dots"]
# Shortcuts that work anywhere on the desktop: action -> label
ACTIONS = {"listen": "Turn listening on or off", "stop": "Stop the current work",
           "orb": "Show or hide the orb", "region": "Select part of the screen",
           "selection": "Actions for the selected text"}
_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


def clean(values: dict) -> dict:
    """A theme with only known keys and values in range; used for imported packs too."""
    theme = values.get("theme") if values.get("theme") in THEMES else "default"
    accent, second, radius, blur, solid, glow, shadow = THEMES[theme]
    found = {"theme": theme, "accent": accent, "second": second, "radius": radius,
             "blur": blur, "solid": solid, "glow": glow, "shadow": shadow, "scale": 100,
             "background": "none", "contrast": False}
    for key, (low, high) in RANGES.items():
        try:
            found[key] = max(low, min(high, int(values[key])))
        except (KeyError, ValueError, TypeError):
            pass
    for key in ("accent", "second"):
        if _COLOR.fullmatch(str(values.get(key, ""))):
            found[key] = values[key]
    if values.get("background") in BACKGROUNDS:
        found["background"] = values["background"]
    found["contrast"] = bool(values.get("contrast"))
    return found


class Appearance(Feature):
    id = "appearance"
    title = "Themes and accessibility"
    summary = "Styles, effects, contrast, size and keyboard shortcuts"
    group = "System"

    def data(self):
        return self.store({"look": {}, "packs": {}, "keys": {}})

    def look(self) -> dict:
        """What the window applies on top of its own settings; {} changes nothing."""
        saved = self.data().load()["look"]
        found = clean(saved) if saved else {}
        if self.hub.features["performance"].pressure:
            found = {**found, "blur": 0, "glow": 0, "background": "none", "solid": 100}
        return found

    def hotkeys(self) -> dict:
        controller = self.hub.controller
        do = {
            "listen": lambda: controller.listen(not controller.listening),
            "stop": controller.stop,
            "orb": lambda: self.hub.features["desktop"].toggle("orb"),
            "region": lambda: self.hub.features["region"].capture(),
            "selection": lambda: self.hub.features["selection"].capture(),
        }
        return {keys: do[name] for name, keys in self.data().load()["keys"].items()
                if name in do and keys and name != "selection"}

    def page(self):
        data = self.data().load()
        look = clean(data["look"])
        sliders = [field(key, label, "number", look[key]) for key, label in (
            ("blur", "Blur"), ("solid", "Opacity (%)"), ("glow", "Glow"),
            ("shadow", "Shadow (%)"), ("radius", "Corner roundness"),
            ("scale", "Size of everything (%)"))]
        return [
            form("theme", "Apply", field("theme", "Theme", "select", look["theme"],
                                         list(THEMES))),
            form("effects", "Save", *sliders,
                 field("accent", "Accent colour", "color", look["accent"]),
                 field("background", "Moving background", "select", look["background"],
                       BACKGROUNDS),
                 field("contrast", "High contrast", "check", look["contrast"])),
            {"type": "buttons", "buttons": [
                button("Back to the defaults", "reset"), button("Export the theme", "export")]},
            form("save_pack", "Save", field("name", "Save as a theme pack")),
            items([item(name, pack.get("theme", ""), button("Apply", "use", name=name),
                        button("Delete", "drop", "Delete this?", name=name))
                   for name, pack in data["packs"].items()], "No theme packs yet."),
            form("import_pack", "Add", field("path", "Theme pack file", "file")),
            note("Shortcuts work anywhere on the desktop, written like ctrl+alt+m. Empty "
                 "turns one off. Animations are set in Settings."),
            form("keys", "Save", *[field(name, label, value=data["keys"].get(name, "")
                                         .replace("<", "").replace(">", ""))
                                   for name, label in ACTIONS.items()]),
        ]

    def _set(self, look: dict) -> None:
        store = self.data()
        store.save({**store.load(), "look": look})

    def act_theme(self, args):
        current = clean(self.data().load()["look"])
        # A new theme brings its own colours and effects; size and contrast stay.
        self._set(clean({"theme": args.get("theme"), "scale": current["scale"],
                         "contrast": current["contrast"]}))

    def act_effects(self, args):
        self._set(clean({**self.data().load()["look"], **args}))

    def act_reset(self, args):
        self._set({})

    def act_export(self, args):
        return {"output": json.dumps(clean(self.data().load()["look"]), indent=1)}

    def act_save_pack(self, args):
        name = str(args.get("name", "")).strip()[:40]
        if not name:
            raise FeatureError("Give it a name.")
        store = self.data()
        data = store.load()
        data["packs"][name] = clean(data["look"])
        store.save(data)

    def act_import_pack(self, args):
        path = Path(str(args.get("path", "")))
        if not path.is_file() or path.stat().st_size > 100_000:
            raise FeatureError("Choose a theme pack file.")
        store = self.data()
        data = store.load()
        data["packs"][path.stem[:40]] = clean(json.loads(path.read_text("utf-8")))
        store.save(data)

    def act_use(self, args):
        self._set(self.data().load()["packs"][args["name"]])

    def act_drop(self, args):
        store = self.data()
        data = store.load()
        data["packs"].pop(args.get("name"), None)
        store.save(data)

    def act_keys(self, args):
        keys = {}
        for name in ACTIONS:
            written = str(args.get(name, "")).strip()
            if written and not (parsed := hotkeys.parse(written)):
                raise FeatureError("Write a shortcut like ctrl+alt+m.")
            keys[name] = parsed if written else ""
        store = self.data()
        store.save({**store.load(), "keys": keys})
        return "Saved."
