"""Choices that take effect at once, without reloading the models."""

import re

from memo.settings import config

ON_OFF = ("on", "off")
# name -> (default, allowed values; None means any short text)
PREFERENCES: dict[str, tuple[str, tuple[str, ...] | None]] = {
    "THEME": ("dark", ("dark", "light", "system")),
    "ACCENT": ("violet", ("violet", "blue", "green", "rose", "amber", "cyan", "custom")),
    "TEXT_SIZE": ("normal", ("small", "normal", "large")),
    "ACCENT_COLOR": ("#7c6cff", None),  # used when ACCENT is "custom"
    "GLASS": ("medium", ("off", "low", "medium", "high")),  # how see-through panels are
    "ANIMATIONS": ("on", ("on", "reduced", "off")),
    "SIDEBAR": ("open", ("open", "collapsed")),
    "UI_LANGUAGE": ("en", None),  # the language of the window: "en", "fa" or an added one
    "WAKE_WORD": ("on", ON_OFF),
    "WAKE_NAME": (config.DEFAULT_NAMES, None),
    "WAKE_SOUND": ("on", ON_OFF),
    "FOLLOW_UP": ("15", ("0", "5", "15", "30", "60")),
    "LIVE_TEXT": ("on", ON_OFF),
    "MIC_DEVICE": ("", None),  # empty: the system's default microphone
    "MIC_SENSITIVITY": ("normal", ("low", "normal", "high")),
    "PAUSE": ("normal", ("short", "normal", "long")),
    "SPEECH_ACCURACY": ("balanced", ("fast", "balanced", "accurate")),
    "MONITOR": ("1", tuple("12345678")),  # which screen MeMo looks at and works on
    "AUTOPILOT": ("on", ON_OFF),  # operate the screen without asking at each step
    "NO_ASK": ("off", ON_OFF),  # ask only before critical actions
    "CRITICAL_CONFIRM": ("voice", ("voice", "click")),
    "CONFIRM_SECONDS": ("60", ("15", "30", "60", "120")),
    "STATUS_BAR": ("on", ON_OFF),  # the small status box that stays above every program
    "PLAN_FIRST": ("on", ON_OFF),  # the model analyzes a request before acting on it
    "CLOSE_TO_TRAY": ("on", ON_OFF),
    "AUTOSTART": ("off", ON_OFF),
    "LOCAL_API": ("off", ON_OFF),  # other programs on this computer may send commands
    "IDLE_UNLOAD": ("0", ("0", "5", "15", "60")),  # minutes; used when the model starts
}
MAX_TEXT = 200
SENSITIVITY = {"low": 0.025, "normal": 0.012, "high": 0.006}  # quietest speech level
BEAM_SIZE = {"fast": 1, "balanced": 3, "accurate": 5}  # guesses kept by speech recognition
PAUSE_SECONDS = {"short": 0.45, "normal": 0.65, "long": 1.1}


def valid(name: str, value: object) -> bool:
    if name not in PREFERENCES or not isinstance(value, str):
        return False
    if name == "UI_LANGUAGE":
        # Built in, or added with the Localization studio.
        if value in ("en", "fa"):
            return True
        if not re.fullmatch(r"[a-z]{2,3}(-[A-Z]{2})?", value):
            return False
        return (config.load_settings().data_dir / "data" / "lang" / f"{value}.json").is_file()
    allowed = PREFERENCES[name][1]
    return len(value) <= MAX_TEXT if allowed is None else value in allowed


def load() -> dict[str, str]:
    saved = config.read_saved()
    return {
        name: saved[name] if valid(name, saved.get(name)) else default
        for name, (default, _) in PREFERENCES.items()
    }
