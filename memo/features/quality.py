"""Quality centre: tests, module health, dependencies, versions, speed and accessibility,
put together in a report a developer can read."""

import platform
import sys
import time
import tomllib
from datetime import datetime
from html.parser import HTMLParser
from importlib import metadata
from pathlib import Path

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet

from memo import __version__
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    heading,
    item,
    items,
    note,
    text,
)
from memo.features.common import run
from memo.settings import permissions

ROOT = Path(__file__).resolve().parents[2]
SLOW_MS = 1000


def requirements() -> list[str]:
    path = ROOT / "pyproject.toml"
    if path.is_file():
        return tomllib.loads(path.read_text("utf-8"))["project"]["dependencies"]
    try:
        return [r for r in metadata.requires("memo") or [] if "extra ==" not in r]
    except metadata.PackageNotFoundError:
        return []


def dependencies(wanted: list[str] | None = None) -> list[tuple[str, bool, str]]:
    """(package, fine, installed version or what is wrong), for this system."""
    found = []
    for line in requirements() if wanted is None else wanted:
        need = Requirement(line)
        if need.marker and not need.marker.evaluate():
            continue
        try:
            version = metadata.version(need.name)
        except metadata.PackageNotFoundError:
            found.append((need.name, False, "not installed"))
            continue
        fine = need.specifier.contains(version, prereleases=True)
        found.append((need.name, fine, version if fine else f"{version}, needs {need.specifier}"))
    return found


def versions() -> list[tuple[str, bool, str]]:
    path = ROOT / "pyproject.toml"
    wanted = tomllib.loads(path.read_text("utf-8"))["project"]["requires-python"] \
        if path.is_file() else ">=3.12"
    current = platform.python_version()
    return [("Python", SpecifierSet(wanted).contains(current), f"{current} ({wanted})"),
            ("System", sys.platform in ("linux", "win32"), platform.platform()),
            ("MeMo", True, __version__)]


class _Page(HTMLParser):
    """Controls a screen reader could not name, and pictures without a description."""

    def __init__(self) -> None:
        super().__init__()
        self.problems: list[str] = []
        self.open: list[list] = []  # buttons being read: [attributes, has text]
        self.labels = 0
        self.language = False

    def handle_starttag(self, tag, attributes):
        found = dict(attributes)
        named = any(found.get(k) for k in ("aria-label", "title", "aria-labelledby", "data-tip"))
        where = f"line {self.getpos()[0]}"
        if tag == "html":
            self.language = bool(found.get("lang"))
        elif tag == "label":
            self.labels += 1
        elif tag == "button":
            self.open.append([named, where])
        elif tag == "img" and "alt" not in found:
            self.problems.append(f"Picture without a description ({where})")
        elif tag in ("input", "select", "textarea") and not self.labels and not named \
                and found.get("type") != "hidden" and not found.get("placeholder"):
            self.problems.append(f"Field without a name ({where})")

    def handle_data(self, data):
        if self.open and data.strip():
            self.open[-1][0] = True

    def handle_endtag(self, tag):
        if tag == "label":
            self.labels -= 1
        elif tag == "button" and self.open:
            named, where = self.open.pop()
            if not named:
                self.problems.append(f"Button without a name ({where})")


def accessibility(html: str) -> list[str]:
    page = _Page()
    page.feed(html)
    return ([] if page.language else ["The page does not name its language"]) + page.problems


class Quality(Feature):
    id = "quality"
    title = "Quality centre"
    summary = "Tests, module health, dependencies, speed and accessibility"
    group = "System"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.results: list[tuple[str, list[tuple[str, bool, str]]]] = []
        self.tests = ""

    def health(self) -> tuple[list, list]:
        """Every page is drawn and timed; every tool must have a permission."""
        health, speed = [], []
        for feature in self.hub.features.values():
            if feature is self:
                continue
            started = time.perf_counter()
            try:
                feature.page()
                tools = [t.name for t in feature.tools()]
                unknown = [name for name in tools if not permissions.title_of(name)]
                health.append((feature.id, not unknown,
                               f"no permission: {', '.join(unknown)}" if unknown
                               else f"page and {len(tools)} tools"))
            except Exception as error:  # this is what is being looked for
                health.append((feature.id, False, f"{type(error).__name__}: {error}"[:200]))
            spent = (time.perf_counter() - started) * 1000
            speed.append((feature.id, spent < SLOW_MS, f"{spent:.0f} ms"))
        return health, sorted(speed, key=lambda s: -float(s[2].split()[0]))[:8]

    def check(self) -> None:
        health, speed = self.health()
        page = (ROOT / "memo" / "ui" / "index.html").read_text("utf-8")
        problems = accessibility(page)
        self.results = [
            ("Modules", health), ("Dependencies", dependencies()), ("Versions", versions()),
            ("Page drawing time", speed),
            ("Accessibility", [(p, False, "") for p in problems]
             or [("index.html", True, "no problems found")]),
        ]

    def run_tests(self) -> str:
        if not (ROOT / "tests").is_dir():
            raise FeatureError("The tests come with the source code only.")
        try:
            metadata.version("pytest")
        except metadata.PackageNotFoundError:
            raise FeatureError("pytest is not installed; install the development "
                               "packages first.") from None
        code, out = run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                         str(ROOT / "tests")], 900)
        self.tests = ("✓ " if code == 0 else "✗ ") + "\n".join(out.strip().splitlines()[-25:])
        return self.tests

    def report(self) -> str:
        lines = [f"# MeMo quality report — {datetime.now():%Y-%m-%d %H:%M}", ""]
        for title, rows in self.results:
            lines += [f"## {title}", *(f"- {'OK  ' if ok else 'FAIL'} {name}: {detail}"
                                       for name, ok, detail in rows), ""]
        if self.tests:
            lines += ["## Tests", "```", self.tests, "```"]
        return "\n".join(lines)

    def page(self):
        blocks = [
            note("Checks of this installation. Tests on Windows and on Linux have to be run "
                 "on each system."),
            buttons(button("Check now", "check"), button("Run the tests", "tests"),
                    button("Save report", "export")),
        ]
        for title, rows in self.results:
            bad = [r for r in rows if not r[1]]
            shown = rows if title in ("Versions", "Page drawing time", "Accessibility") else bad
            blocks += [heading(title), items(
                [item(name, detail, badge="OK" if ok else "Failed")
                 for name, ok, detail in shown], "No problems found.")]
        if self.tests:
            blocks.append(text(self.tests))
        return blocks

    def act_check(self, _):
        self.check()

    def act_tests(self, _):
        self.run_tests()

    def act_export(self, _):
        if not self.results:
            self.check()
        path = self.hub.data_dir / "data" / "reports" / f"quality-{datetime.now():%Y%m%d-%H%M}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.report(), "utf-8")
        return {"message": "Saved.", "output": str(path)}
