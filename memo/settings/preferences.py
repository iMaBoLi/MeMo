"""Choices that take effect at once, without reloading the models."""

from memo.settings import config

ON_OFF = ("on", "off")
# name -> (default, allowed values; None means any short text)
PREFERENCES: dict[str, tuple[str, tuple[str, ...] | None]] = {
    # Look
    "THEME": ("dark", ("dark", "light", "system")),
    "ACCENT": ("violet", ("violet", "blue", "green", "rose", "amber", "cyan")),
    "UI_SCALE": ("100", ("90", "100", "110", "125")),  # percent
    "ANIMATIONS": ("on", ON_OFF),
    "SIDE_MENU": ("on", ON_OFF),  # the left panel: open, or put away
    # Voice
    "MIC_DEVICE": ("", None),  # empty: the system's default microphone
    "MIC_SENSITIVITY": ("normal", ("low", "normal", "high")),
    "WAKE_WORD": ("on", ON_OFF),
    "WAKE_NAME": (config.DEFAULT_NAMES, None),
    "FOLLOW_UP": ("15", ("0", "5", "15", "30", "60")),
    "STT_MODE": ("fast", ("fast", "balanced", "accurate")),  # speed against accuracy
    "SPEECH_PAUSE": ("0.5", ("0.3", "0.5", "0.65", "1")),  # seconds of silence that end a sentence
    "STT_WORDS": ("", None),  # names and words the speech model should expect
    "SPEAK": ("off", ON_OFF),  # read replies aloud
    "WAKE_SOUND": ("on", ON_OFF),  # a chime when the name is heard
    # Desktop
    "FLOATING_PANEL": ("on", ON_OFF),  # the small panel shown while MeMo is not in front
    "MONITOR": ("1", tuple("12345678")),  # which screen MeMo looks at and works on
    "PUSH_TO_TALK": ("ctrl+alt+space", None),  # hold and speak; empty: off
    "MINI_KEY": ("ctrl+alt+m", None),  # open or close the floating panel
    "CLOSE_TO_TRAY": ("on", ON_OFF),
    "AUTOSTART": ("off", ON_OFF),
    # Recording and replaying tasks
    "RECORD_KEY": ("f9", ("f8", "f9", "f10")),  # ends a recording
    "COUNTDOWN": ("3", ("0", "3", "5", "10")),  # seconds before it starts
    "REPLAY_SPEED": ("1", ("1", "1.5", "2", "4")),
    "REPLAY_CHECK": ("continue", ("off", "continue", "stop")),  # a screen that looks different
    "REPLAY_PATIENCE": ("15", ("5", "15", "60")),  # seconds to wait for it to look as recorded
    "KEEP_RECORDINGS": ("200", ("50", "200", "500", "1000")),  # unnamed ones
    # Models and asking
    "MAX_STEPS": ("40", ("20", "40", "80", "150")),  # actions for one task
    "APPROVAL_SECONDS": ("60", ("30", "60", "120", "300")),  # to answer a question
    "IDLE_UNLOAD": ("0", ("0", "5", "15", "60")),  # minutes; used when the model starts
    "PLAN_FIRST": ("on", ON_OFF),  # the model analyzes a request before acting on it
    "PLAN_LEVEL": ("full", ("brief", "full")),  # how much the rewrite spells out
    "PLAN_WORDS": ("2", ("2", "6", "12")),  # shorter requests are not rewritten
    "ALWAYS_WORDS": ("1", ("1", "2", "3")),  # without the name, shorter speech is ignored
    # every risky step, only the critical steps on screen, or only critical actions
    "ASK": ("screen", ("every", "screen", "critical")),
    "CRITICAL_CONFIRM": ("voice", ("voice", "click")),
}
MAX_TEXT = 200
SENSITIVITY = {"low": 0.025, "normal": 0.012, "high": 0.006}  # quietest speech level


# speech mode -> guesses kept while decoding
BEAMS = {"fast": 1, "balanced": 3, "accurate": 5}


def valid(name: str, value: object) -> bool:
    if name not in PREFERENCES or not isinstance(value, str):
        return False
    allowed = PREFERENCES[name][1]
    return len(value) <= MAX_TEXT if allowed is None else value in allowed


def load() -> dict[str, str]:
    saved = config.read_saved()
    if "ASK" not in saved:  # earlier versions had two switches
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
