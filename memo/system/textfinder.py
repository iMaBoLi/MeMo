"""Find written text on the screen, so a click lands on it and not beside it.

Two sources, both built into the system where possible: the names and rectangles the
accessibility interface reports (Windows UI Automation; any language), then optical
character recognition (the Windows OCR engine, or tesseract when it is installed).
Positions are screen pixels.
"""

import base64
import csv
import io
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

log = logging.getLogger(__name__)

# Words that say what kind of thing is meant, not what is written on it.
_FILLERS = {"the", "a", "button", "icon", "link", "tab", "menu", "item", "on", "دکمه", "دکمهٔ",
            "آیکون", "لینک", "گزینه", "گزینهٔ", "منو", "منوی", "زبانه", "تب", "روی"}
_LETTERS = str.maketrans({"ي": "ی", "ك": "ک", "ة": "ه", "ۀ": "ه", "\u200c": " "})

# The script gets no text from outside as code: the picture's path comes by environment.
WINDOWS_ELEMENTS = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -Name Dpi -Namespace MeMo -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); [DllImport("user32.dll")] public static extern System.IntPtr GetForegroundWindow();'
[void][MeMo.Dpi]::SetProcessDPIAware()
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$window = [System.Windows.Automation.AutomationElement]::FromHandle([MeMo.Dpi]::GetForegroundWindow())
$all = $window.FindAll('Descendants', [System.Windows.Automation.Condition]::TrueCondition)
$found = foreach ($node in $all) {
  $c = $node.Current
  if ($c.Name -and -not $c.IsOffscreen -and $c.Name.Length -le 200) {
    $r = $c.BoundingRectangle
    if ($r.Width -gt 0 -and $r.Height -gt 0) {
      ,@($c.Name, [int]$r.X, [int]$r.Y, [int]$r.Width, [int]$r.Height)
    }
  }
}
ConvertTo-Json -Compress -Depth 3 @($found)
"""  # noqa: E501 - PowerShell

WINDOWS_OCR = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$task = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
  $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait($operation, $type) {
  $running = $task.MakeGenericMethod($type).Invoke($null, @($operation))
  $running.Wait(-1) | Out-Null
  $running.Result
}
$file = Wait ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:MEMO_PICTURE)) ([Windows.Storage.StorageFile])
$stream = Wait ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Wait ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Wait ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$result = Wait ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$lines = foreach ($line in $result.Lines) {
  ,@(foreach ($w in $line.Words) {
    $r = $w.BoundingRect
    ,@($w.Text, [int]$r.X, [int]$r.Y, [int]$r.Width, [int]$r.Height)
  })
}
$stream.Dispose()
ConvertTo-Json -Compress -Depth 4 @($lines)
"""  # noqa: E501 - PowerShell


@dataclass(frozen=True)
class Box:
    text: str
    left: int
    top: int
    width: int
    height: int

    @property
    def center(self) -> tuple[int, int]:
        return self.left + self.width // 2, self.top + self.height // 2


def normalize(text: str) -> str:
    """Compare text whatever its case, punctuation or Arabic and Persian letter forms."""
    words = re.sub(r"[^\w\s]", " ", text.lower().translate(_LETTERS)).split()
    return " ".join(words)


def wanted_text(target: str) -> str:
    """The written part of a description such as 'the "Save" button'."""
    if quoted := re.search(r"[\"'«“]([^\"'«»“”]+)[\"'»”]", target):
        return normalize(quoted.group(1))
    words = normalize(target).split()
    return " ".join(word for word in words if word not in _FILLERS) or " ".join(words)


def score(query: str, text: str) -> int:
    """3: the same text; 2: it contains the words; 1: nearly the same; 0: something else."""
    found = normalize(text)
    if not query or not found:
        return 0
    if found == query:
        return 3
    if f" {query} " in f" {found} " and len(found) <= len(query) * 4:
        return 2
    if len(query) >= 4 and SequenceMatcher(None, query, found).ratio() >= 0.8:
        return 1
    return 0


def matches(query: str, boxes: list[Box]) -> list[Box]:
    """The boxes with the best kind of match, in reading order."""
    rated = [(score(query, box.text), box) for box in boxes]
    best = max((rating for rating, _ in rated), default=0)
    if not best:
        return []
    found = sorted((box for rating, box in rated if rating == best),
                   key=lambda box: (box.top, box.left, box.width * box.height))
    # A button and the label inside it are one place, not two.
    kept: list[Box] = []
    for box in found:
        x, y = box.center
        if not any(abs(x - o.center[0]) <= 12 and abs(y - o.center[1]) <= 12 for o in kept):
            kept.append(box)
    return kept


def phrases(lines: list[list[Box]], words: int) -> list[Box]:
    """Every run of neighbouring words of a line, up to one longer than what is sought."""
    found = []
    for line in lines:
        for start in range(len(line)):
            for end in range(start + 1, min(len(line), start + words + 1) + 1):
                run = line[start:end]
                left, top = min(b.left for b in run), min(b.top for b in run)
                found.append(Box(" ".join(b.text for b in run), left, top,
                                 max(b.left + b.width for b in run) - left,
                                 max(b.top + b.height for b in run) - top))
    return found


def _powershell(script: str, **env: str) -> list:
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    done = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        capture_output=True, timeout=20, env={**os.environ, **env}, check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return json.loads(done.stdout.decode("utf-8-sig").strip() or "[]")


def elements() -> list[Box]:
    """What the window in front says it holds; empty where this cannot be asked."""
    if sys.platform != "win32":
        return []
    try:
        return [Box(*one) for one in _powershell(WINDOWS_ELEMENTS)]
    except (OSError, subprocess.SubprocessError, ValueError, TypeError):
        log.debug("Could not read the window's elements", exc_info=True)
        return []


def _capture(area: dict[str, int], target: Path) -> None:
    import mss
    import mss.tools

    with mss.MSS() as screen:
        image = screen.grab(area)
    mss.tools.to_png(image.rgb, image.size, output=str(target))


def _tesseract(picture: Path) -> list[list[Box]]:
    program = shutil.which("tesseract")
    if not program:
        return []
    listed = subprocess.run([program, "--list-langs"], capture_output=True, text=True,
                            timeout=10).stdout.split()
    languages = "+".join(code for code in ("eng", "fas") if code in listed) or "eng"
    output = subprocess.run(
        [program, str(picture), "stdout", "-l", languages, "--psm", "11", "tsv"],
        capture_output=True, text=True, encoding="utf-8", timeout=30, check=True).stdout
    lines: dict[tuple, list[Box]] = {}
    for row in csv.DictReader(io.StringIO(output), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row.get("level") != "5" or not (row.get("text") or "").strip():
            continue
        key = (row["block_num"], row["par_num"], row["line_num"])
        lines.setdefault(key, []).append(Box(row["text"], int(row["left"]), int(row["top"]),
                                             int(row["width"]), int(row["height"])))
    return list(lines.values())


def read_screen(area: dict[str, int]) -> list[list[Box]]:
    """The lines of words that optical recognition reads on one monitor."""
    with tempfile.TemporaryDirectory() as folder:
        picture = Path(folder) / "screen.png"
        try:
            _capture(area, picture)
            if sys.platform == "win32":
                lines = [[Box(*word) for word in line]
                         for line in _powershell(WINDOWS_OCR, MEMO_PICTURE=str(picture))]
            else:
                lines = _tesseract(picture)
        except Exception:  # screen capture and the engines raise many types
            log.warning("Could not read the text on the screen", exc_info=True)
            return []
    left, top = area["left"], area["top"]
    return [[Box(b.text, b.left + left, b.top + top, b.width, b.height) for b in line]
            for line in lines]


def _on(area: dict[str, int], box: Box) -> bool:
    x, y = box.center
    return (area["left"] <= x < area["left"] + area["width"]
            and area["top"] <= y < area["top"] + area["height"])


def find(text: str, area: dict[str, int]) -> list[Box]:
    """Where the text is written on this monitor; several places come in reading order."""
    query = wanted_text(text)
    if not query:
        return []
    if found := matches(query, [box for box in elements() if _on(area, box)]):
        return found
    return matches(query, phrases(read_screen(area), len(query.split())))
