"""The buttons and fields of a window, through the system's accessibility interface."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HELPER = Path(__file__).with_name("atspi_helper.py")

# Title, verb, number and text arrive as environment variables, never as script text.
WINDOWS_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$A = [System.Windows.Automation.AutomationElement]
$yes = [System.Windows.Automation.Condition]::TrueCondition
$window = $A::RootElement.FindAll('Children', $yes) |
  Where-Object { $_.Current.Name -like "*$env:MEMO_TITLE*" } | Select-Object -First 1
if (-not $window) { throw 'No window with that title.' }
$kinds = 'button','checkbox','radiobutton','edit','menuitem','hyperlink','combobox','tabitem','listitem'
$found = @($window.FindAll('Descendants', $yes) | Where-Object {
  $kinds -contains $_.Current.ControlType.ProgrammaticName.Split('.')[1].ToLower() -and
  -not $_.Current.IsOffscreen } | Select-Object -First 150)
if ($env:MEMO_VERB -eq 'list') {
  ConvertTo-Json -Compress @($found | ForEach-Object { @{
    role = $_.Current.ControlType.ProgrammaticName.Split('.')[1].ToLower()
    name = $_.Current.Name } })
} else {
  $node = $found[[int]$env:MEMO_NUMBER - 1]
  if ($env:MEMO_VERB -eq 'press') {
    $p = $null
    if ($node.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$p)) { $p.Invoke() }
    elseif ($node.TryGetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern, [ref]$p)) { $p.Toggle() }
    else { $node.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select() }
  } else {
    if ($node.Current.IsPassword) { throw 'MeMo does not type passwords.' }
    $node.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).SetValue($env:MEMO_TEXT)
  }
}
"""


class ElementsError(Exception):
    pass


def linux_python() -> str:
    """A Python that can import the AT-SPI bindings, or ""."""
    for python in ("/usr/bin/python3", shutil.which("python3")):
        if python and Path(python).exists() and subprocess.run(
            [python, "-c", "import gi; gi.require_version('Atspi','2.0')"],
            capture_output=True, timeout=10,
        ).returncode == 0:
            return python
    return ""


def call(verb: str, title: str, number: int = 0, value: str = "") -> str:
    if sys.platform == "win32":
        argv = ["powershell", "-NoProfile", "-NonInteractive", "-Command", WINDOWS_SCRIPT]
    else:
        python = linux_python()
        if not python:
            raise ElementsError("Install python3-gi and gir1.2-atspi-2.0 to read window "
                                "elements. Until then MeMo uses screenshots.")
        argv = [python, str(HELPER), verb, title, str(number), value]
    env = {**os.environ, "MEMO_VERB": verb, "MEMO_TITLE": title, "MEMO_NUMBER": str(number),
           "MEMO_TEXT": value}
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=30, env=env)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ElementsError("Could not read the window.") from error
    if done.returncode:
        reason = (done.stderr.strip().splitlines() or ["Could not read the window."])[-1]
        raise ElementsError(reason[:200])
    return done.stdout


def listed(title: str) -> list[dict[str, str]]:
    found = json.loads(call("list", title) or "[]")
    return found if isinstance(found, list) else [found]
