"""Write a file so that a crash or power cut leaves the old one or the new one, whole."""

import os
from pathlib import Path


def write_text(path: Path, text: str, mode: int = 0o666) -> None:
    """mode applies from the first byte; 0o600 for files that hold secrets."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.unlink(missing_ok=True)
    handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    with os.fdopen(handle, "w", encoding="utf-8") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)
