"""Bring the settings and data of an earlier version up to date, once, with a copy kept.

Each step changes the files from one data version to the next. A new format gets a new
step at the end; a step is never edited after it has been released.
"""

import json
import logging
import zipfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from memo.core import atomic

log = logging.getLogger(__name__)


def _private_settings(base: Path) -> None:
    """Version 1: the settings file, which can hold API keys, is readable by its owner only."""
    path = base / "config" / "settings.json"
    if path.is_file():
        path.chmod(0o600)


STEPS: tuple[Callable[[Path], None], ...] = (_private_settings,)
CURRENT = len(STEPS)


def version_of(base: Path) -> int:
    try:
        return int(json.loads((base / "config" / "version.json").read_text("utf-8"))["data"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def _copy(base: Path, have: int) -> None:
    """The settings and data as they were, in case a step goes wrong."""
    files = [path for top in ("config", "data")
             for path in (base / top).glob("*.*") if path.is_file()]
    if not files:
        return  # a fresh installation has nothing to keep
    target = base / "data" / "backups" / f"before-v{CURRENT}-{datetime.now():%Y%m%d-%H%M%S}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(base).as_posix())
    target.chmod(0o600)
    log.warning("Data version %s: a copy of the old files is in %s", have, target)


def run(base: Path) -> int:
    """Apply the steps not yet applied; return the data version now on disk."""
    have = version_of(base)
    if have > CURRENT:
        log.warning("These files were written by a newer MeMo (data version %s)", have)
        return have
    if have == CURRENT:
        return have
    _copy(base, have)
    (base / "config").mkdir(parents=True, exist_ok=True)  # a fresh installation has none
    for number, step in enumerate(STEPS[have:], have + 1):
        step(base)
        atomic.write_text(base / "config" / "version.json", json.dumps({"data": number}))
    return CURRENT
