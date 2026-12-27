"""The settings file: written with every option, exported, and loaded back."""

import json
from pathlib import Path

from memo.settings import config, permissions, preferences

# name -> default. An empty model means "choose for this computer".
MODEL_DEFAULTS = {
    "MEMO_AI": "local",
    "MEMO_LANGUAGE": "Persian",
    "LOCAL_GPU": "auto",
    "LOCAL_MODEL": "",
    "STT_MODEL": "",
}
MAX_BYTES = 100_000


class SettingsProblem(Exception):
    """A failure whose message is safe to show to the user."""


def defaults() -> dict[str, str]:
    return {
        **MODEL_DEFAULTS,
        "LLM_API_KEY": "",
        **{name: default for name, (default, _) in preferences.PREFERENCES.items()},
        **{permissions.key(group.id): "normal" for group in permissions.GROUPS},
    }


def complete() -> None:
    """Write every option into the file, so it can be read and edited by hand."""
    path = config.settings_file()
    saved = config.read_saved()
    if path.is_file() and not saved:
        return  # empty or damaged: leave the user's text for them to repair
    if missing := {key: value for key, value in defaults().items() if key not in saved}:
        config.write({**saved, **missing})


def export(target: Path) -> None:
    """A copy to keep or move to another computer. Keys are secrets and stay here."""
    saved = {**defaults(), **config.read_saved()}
    shared = {key: saved[key] for key in defaults() if key != "LLM_API_KEY"}
    target.write_text(json.dumps(shared, indent=2, ensure_ascii=False), encoding="utf-8")


def _valid(key: str, value: object) -> bool:
    if not isinstance(value, str):
        return False
    if key in preferences.PREFERENCES:
        return preferences.valid(key, value)
    if key.startswith("ALLOW_"):
        # A file from elsewhere must not switch confirmations off.
        return value in permissions.LEVELS and value != "always"
    return len(value) <= preferences.MAX_TEXT


def load(source: Path) -> int:
    """Take over the recognised settings of a file; return how many."""
    try:
        if source.stat().st_size > MAX_BYTES:
            raise SettingsProblem("That file is too large to be a settings file.")
        found = json.loads(source.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise SettingsProblem("That file could not be read as settings.") from error
    known = defaults()
    del known["LLM_API_KEY"]
    taken = {
        key: value
        for key, value in (found.items() if isinstance(found, dict) else ())
        if key in known and _valid(key, value)
    }
    if not taken:
        raise SettingsProblem("That file has no MeMo settings.")
    config.write({**config.read_saved(), **taken})
    return len(taken)
