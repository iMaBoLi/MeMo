"""Choices that take effect at once, without reloading the models."""

from memo.settings import config

ON_OFF = ("on", "off")
# name -> (default, allowed values; None means any short text)
PREFERENCES: dict[str, tuple[str, tuple[str, ...] | None]] = {
    # Look
    "THEME": ("dark", ("dark", "light", "system")),
    "ACCENT": ("violet", ("violet", "blue", "green", "rose", "amber", "cyan")),
    # Voice
    "MIC_DEVICE": ("", None),  # empty: the system's default microphone
    "MIC_SENSITIVITY": ("normal", ("low", "normal", "high")),
    "WAKE_WORD": ("on", ON_OFF),
    "WAKE_NAME": (config.DEFAULT_NAMES, None),
    "FOLLOW_UP": ("15", ("0", "5", "15", "30", "60")),
    "SPEAK": ("off", ON_OFF),  # read replies aloud
    # Desktop
    "FLOATING_PANEL": ("on", ON_OFF),  # the small panel shown while MeMo is not in front
    "MONITOR": ("1", tuple("12345678")),  # which screen MeMo looks at and works on
    "PUSH_TO_TALK": ("ctrl+alt+space", None),  # hold and speak; empty: off
    "MINI_KEY": ("ctrl+alt+m", None),  # open or close the floating panel
    "CLOSE_TO_TRAY": ("on", ON_OFF),
    "AUTOSTART": ("off", ON_OFF),
    # Models and asking
    "IDLE_UNLOAD": ("0", ("0", "5", "15", "60")),  # minutes; used when the model starts
    "PLAN_FIRST": ("on", ON_OFF),  # the model analyzes a request before acting on it
    # every risky step, only the critical steps on screen, or only critical actions
    "ASK": ("screen", ("every", "screen", "critical")),
    "CRITICAL_CONFIRM": ("voice", ("voice", "click")),
}
MAX_TEXT = 200
SENSITIVITY = {"low": 0.025, "normal": 0.012, "high": 0.006}  # quietest speech level


def valid(name: str, value: object) -> bool:
    if name not in PREFERENCES or not isinstance(value, str):
        return False
    allowed = PREFERENCES[name][1]
    return len(value) <= MAX_TEXT if allowed is None else value in allowed


def load() -> dict[str, str]:
    saved = config.read_saved()
    if "ASK" not in saved:  # before 2.0 this was two switches
        if saved.get("NO_ASK") == "on":
            saved["ASK"] = "critical"
        elif saved.get("AUTOPILOT") == "off":
            saved["ASK"] = "every"
    if not str(saved.get("WAKE_NAME", "")).isascii():  # a name English speech cannot say
        saved.pop("WAKE_NAME")
    return {
        name: saved[name] if valid(name, saved.get(name)) else default
        for name, (default, _) in PREFERENCES.items()
    }
