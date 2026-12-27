"""Theme styles and effects, theme packs, contrast, scale and the window's shortcuts."""

import json
import re
from pathlib import Path

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    heading,
    item,
    items,
    note,
)
from memo.system import hotkeys

# name -> accent, second colour, corner radius, blur px, panel solidity %, glow px, shadow %,
# moving background, and the light or dark it is made for ("" keeps the user's choice).
# The colours of backgrounds and panels of each theme are in ui/design.css.
THEMES = {
    "default": ("#7c6cff", "#22d3ee", 18, 12, 70, 0, 40, "none", ""),
    "glass": ("#8b7bff", "#67e8f9", 22, 24, 45, 8, 45, "mesh", ""),
    "minimal": ("#94a3b8", "#94a3b8", 8, 0, 100, 0, 0, "none", ""),
    "neon": ("#f0abfc", "#22d3ee", 14, 10, 65, 24, 60, "none", ""),
    "fluent": ("#4f9cf9", "#60cdff", 8, 30, 75, 0, 30, "none", ""),
    "amoled": ("#8b5cf6", "#2dd4bf", 16, 0, 100, 6, 0, "none", "dark"),
    "midnight": ("#4f7cff", "#a78bfa", 16, 16, 72, 6, 60, "stars", "dark"),
    "aurora": ("#10b981", "#a78bfa", 22, 26, 55, 10, 45, "aurora", "dark"),
    "cyberpunk": ("#e11d9b", "#00e5ff", 3, 6, 82, 18, 50, "grid", "dark"),
    "softlight": ("#d9607a", "#e8964a", 24, 18, 80, 0, 35, "mesh", "light"),
}
LABELS = {"default": "Default", "glass": "Glass", "minimal": "Minimal", "neon": "Neon",
          "fluent": "Fluent", "amoled": "AMOLED", "midnight": "Midnight", "aurora": "Aurora",
          "cyberpunk": "Cyberpunk", "softlight": "Soft Light"}
RANGES = {"radius": (0, 32), "blur": (0, 40), "solid": (30, 100), "glow": (0, 40),
          "shadow": (0, 100), "scale": (80, 200),
          "effects": (0, 150), "speed": (50, 200), "density": (70, 130)}
# The person's own choices: another theme does not change them.
OWN = ("scale", "contrast", "effects", "speed", "density")
BACKGROUNDS = ["none", "aurora", "dots", "stars", "grid", "mesh"]
# What the Settings page means: the accent colours and, per glass level, blur and solidity.
ACCENTS = {"violet": "#7c6cff", "blue": "#3b82f6", "green": "#10b981", "rose": "#f43f5e",
           "amber": "#d97706", "cyan": "#0891b2"}
GLASS = {"off": (0, 100), "low": (6, 85), "medium": (12, 70), "high": (20, 50)}
# Shortcuts that work anywhere on the desktop: action -> label
ACTIONS = {"listen": "Turn listening on or off", "stop": "Stop the current work",
           "orb": "Show or hide the orb", "region": "Select part of the screen",
           "selection": "Actions for the selected text"}
_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


def clean(values: dict) -> dict:
    """A theme with only known keys and values in range; used for imported packs too."""
    theme = values.get("theme") if values.get("theme") in THEMES else "default"
    accent, second, radius, blur, solid, glow, shadow, background, _ = THEMES[theme]
    found = {"theme": theme, "accent": accent, "second": second, "radius": radius,
             "blur": blur, "solid": solid, "glow": glow, "shadow": shadow, "scale": 100,
             "effects": 100, "speed": 100, "density": 100,
             "background": background, "contrast": False}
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
    # Who decides the accent and the glass: the theme, or the Settings page. The default
    # theme leaves them to Settings until they are changed here.
    chosen = {"accent_from": found["accent"] != accent,
              "glass_from": (found["blur"], found["solid"]) != (blur, solid)}
    for key, changed in chosen.items():
        given = values.get(key)
        fallback = "theme" if theme != "default" or changed else "settings"
        found[key] = given if given in ("theme", "settings") else fallback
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
            found = {**found, "blur": 0, "glow": 0, "background": "none", "solid": 100,
                     "glass_from": "theme", "effects": 0}
        return found

    def preference_chosen(self, name: str) -> None:
        """A colour or glass level picked on the Settings page takes over from the theme."""
        key = {"ACCENT": "accent_from", "GLASS": "glass_from"}.get(name)
        saved = self.data().load()["look"]
        if key and saved:
            self._set({**clean(saved), key: "settings"})

    def shown(self) -> dict:
        """The look as it is on screen, with what Settings decides written into it."""
        found = clean(self.data().load()["look"])
        prefs = self.hub.controller._prefs
        if found["accent_from"] == "settings":
            own = prefs.get("ACCENT_COLOR", "")
            if prefs.get("ACCENT") == "custom" and _COLOR.fullmatch(own):
                found["accent"] = own
            else:
                found["accent"] = ACCENTS.get(prefs.get("ACCENT"), found["accent"])
        if found["glass_from"] == "settings":
            found["blur"], found["solid"] = GLASS.get(prefs.get("GLASS"), GLASS["medium"])
        return found

    def _mode(self, mode: str) -> None:
        """Switch to the light or dark a theme is made for."""
        if mode in ("light", "dark"):
            self.hub.controller.set_preference("THEME", mode)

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
        look = self.shown()
        sliders = [{**field(key, label, "range", look[key]), "min": RANGES[key][0],
                    "max": RANGES[key][1]} for key, label in (
            ("blur", "Blur"), ("solid", "Opacity (%)"), ("glow", "Glow"),
            ("shadow", "Shadow (%)"), ("radius", "Corner roundness"),
            ("scale", "Size of everything (%)"),
            ("density", "Density (%)"), ("effects", "Strength of effects (%)"),
            ("speed", "Animation speed (%)"))]
        gallery = [{"name": name, "label": LABELS[name], "accent": values[0],
                    "second": values[1], "radius": values[2], "mode": values[8]}
                   for name, values in THEMES.items()]
        return [
            {"type": "themes", "themes": gallery, "current": look["theme"]},
            heading("Edit the theme"),
            note("Changes show at once. Press Save to keep them."),
            {**form("effects", "Save", *sliders,
                    field("accent", "Accent colour", "color", look["accent"]),
                    field("second", "Second colour", "color", look["second"]),
                    field("background", "Moving background", "select", look["background"],
                          BACKGROUNDS),
                    field("contrast", "High contrast", "check", look["contrast"])),
             "live": True},
            buttons(button("Back to the defaults", "reset"), button("Export the theme", "export")),
            heading("My themes"),
            form("save_pack", "Save", field("name", "Save as a theme pack")),
            items([item(name, LABELS.get(pack.get("theme"), ""), button("Apply", "use", name=name),
                        button("Update", "save_pack", "Replace it with the current look?",
                               name=name),
                        button("Duplicate", "duplicate", name=name),
                        button("Export", "export", name=name),
                        button("Delete", "drop", "Delete this?", name=name))
                   for name, pack in data["packs"].items()], "No theme packs yet."),
            form("import_pack", "Add", field("path", "Theme pack file", "file")),
            heading("Keyboard shortcuts"),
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
        # A new theme brings its own colours and looks; the person's own choices stay.
        found = clean({"theme": args.get("theme"), **{key: current[key] for key in OWN}})
        self._set(found)
        self._mode(THEMES[found["theme"]][8])

    def act_effects(self, args):
        before = self.shown()
        saved = self.data().load()["look"]
        found = clean({**(clean(saved) if saved else {}), **args})
        # Only what was really changed is taken away from the Settings page.
        for key, names in (("accent_from", ("accent",)), ("glass_from", ("blur", "solid"))):
            if any(name in args and found[name] != before[name] for name in names):
                found[key] = "theme"
        self._set(found)

    def act_reset(self, args):
        self._set({})

    def act_export(self, args):
        name = str(args.get("name", ""))
        packs = self.data().load()["packs"]
        look = clean(packs[name]) | {"mode": packs[name].get("mode", "")} if name in packs \
            else self._pack()
        text = json.dumps(look, indent=1)
        # Also as a file, ready to be shared and added again on another computer.
        folder = self.hub.data_dir / "themes"
        folder.mkdir(parents=True, exist_ok=True)
        safe = re.sub(r"[^\w\- ]", "_", name).strip() or "theme"
        (folder / f"{safe}.json").write_text(text, "utf-8")
        return {"output": f"{text}\n\n{folder / f'{safe}.json'}"}

    def _pack(self) -> dict:
        """The look on screen, complete, so it is the same wherever it is applied."""
        return {**self.shown(), "accent_from": "theme", "glass_from": "theme",
                "mode": self.hub.controller._prefs.get("THEME", "")}

    def _keep(self, name: str, pack: dict) -> None:
        store = self.data()
        data = store.load()
        data["packs"][name] = pack
        store.save(data)

    def act_save_pack(self, args):
        name = str(args.get("name", "")).strip()[:40]
        if not name:
            raise FeatureError("Give it a name.")
        self._keep(name, self._pack())

    def act_duplicate(self, args):
        packs = self.data().load()["packs"]
        name = str(args.get("name", ""))
        if name not in packs:
            raise FeatureError("That does not exist.")
        number = 2
        while f"{name[:36]} {number}" in packs:
            number += 1
        self._keep(f"{name[:36]} {number}", dict(packs[name]))

    def act_import_pack(self, args):
        path = Path(str(args.get("path", "")))
        if not path.is_file() or path.stat().st_size > 100_000:
            raise FeatureError("Choose a theme pack file.")
        try:
            values = json.loads(path.read_text("utf-8"))
            pack = {**clean(values), "mode": values.get("mode", "")}
        except (ValueError, AttributeError) as error:
            raise FeatureError("Choose a theme pack file.") from error
        self._keep(path.stem[:40], pack)

    def act_use(self, args):
        pack = self.data().load()["packs"][args["name"]]
        self._set(clean(pack))
        self._mode(pack.get("mode", ""))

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
