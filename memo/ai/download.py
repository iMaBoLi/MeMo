"""Download large files with progress, resuming after an interruption."""

import hashlib
import shutil
from collections.abc import Callable
from pathlib import Path

import httpx

Progress = Callable[[int], None]  # bytes received since the last call
SPARE = 200_000_000  # left free on the disk after a download


class DownloadError(Exception):
    """A failure whose message is safe to show to the user."""


def download(url: str, target: Path, progress: Progress, sha256: str | None = None) -> None:
    partial = target.with_name(target.name + ".partial")
    target.parent.mkdir(parents=True, exist_ok=True)
    start = partial.stat().st_size if partial.is_file() else 0
    headers = {"Range": f"bytes={start}-"} if start else {}
    try:
        with httpx.stream(
            "GET", url, headers=headers, follow_redirects=True, timeout=60
        ) as response:
            if response.status_code != 416:  # 416: the partial file is already complete
                response.raise_for_status()
                length = int(response.headers.get("Content-Length") or 0)
                if length + SPARE > shutil.disk_usage(target.parent).free:
                    raise DownloadError(
                        "There is not enough free disk space. Free some space and try again.")
                resumed = response.status_code == 206
                if resumed:
                    progress(start)
                with partial.open("ab" if resumed else "wb") as file:
                    for chunk in response.iter_bytes(1 << 20):
                        file.write(chunk)
                        progress(len(chunk))
    except (httpx.HTTPError, OSError) as error:
        raise DownloadError(
            "The download failed. Check your internet (or VPN) and free disk space, "
            "then try again. It continues where it stopped."
        ) from error
    if sha256:
        with partial.open("rb") as file:
            damaged = hashlib.file_digest(file, "sha256").hexdigest() != sha256
        if damaged:  # deleted only once closed: Windows keeps an open file
            partial.unlink()
            raise DownloadError("The downloaded file is damaged. Try again.")
    partial.replace(target)
