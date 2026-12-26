"""Software manager: installed programs, updates, and install or removal through the
system's own package manager (apt on Linux, winget on Windows)."""

import os
import re
import shutil
import sys
import webbrowser
from pathlib import Path
from urllib.parse import quote_plus

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    item,
    items,
    note,
    text,
)
from memo.features.common import run
from memo.system import installed
from memo.tools.base import Args, Risk, Tool, obj

# A trailing "-" would make apt remove instead of install.
_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.+_-]*[A-Za-z0-9+])?")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
SHOWN = 60


def manager() -> str:
    wanted = "winget" if sys.platform == "win32" else "apt-get"
    return wanted if shutil.which(wanted) else ""


def checked_name(name: str) -> str:
    name = str(name).strip()
    if not _NAME.fullmatch(name):
        raise FeatureError("Write the exact package name.")
    return name


def command(action: str, name: str = "") -> list[str]:
    """The package manager command for info, simulate, install, remove or updates."""
    tool = manager()
    if not tool:
        raise FeatureError("No supported package manager was found (apt or winget).")
    if name:
        name = checked_name(name)
    if tool == "winget":
        exact = ["--id", name, "--exact"]
        agree = ["--accept-source-agreements", "--disable-interactivity"]
        return ["winget", *{
            "info": ["show", *exact], "simulate": ["show", *exact],
            "install": ["install", *exact, "--accept-package-agreements"],
            "remove": ["uninstall", *exact], "updates": ["upgrade"]}[action], *agree]
    if action == "info":
        return ["apt-cache", "show", "--no-all-versions", name]
    if action == "updates":
        return ["apt", "list", "--upgradable"]
    if action == "simulate":
        return ["apt-get", "install", "--simulate", "--no-remove", name]
    change = ["apt-get", action, "-y", name]
    # Changing packages needs the administrator: the system asks for the password itself.
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        if not shutil.which("pkexec"):
            raise FeatureError("Installing needs pkexec, to ask for your password.")
        return ["pkexec", *change]
    return change


def packages() -> list[tuple[str, str]]:
    """(name, version) of what the package manager installed."""
    if manager() == "winget":
        _, out = run(["winget", "list", "--accept-source-agreements",
                      "--disable-interactivity"], 90)
        rows = (re.split(r"\s{2,}", line.strip()) for line in out.splitlines())
        return [(r[1], r[2]) for r in rows if len(r) >= 3 and _NAME.fullmatch(r[1])]
    if not shutil.which("dpkg-query"):
        return []
    _, out = run(["dpkg-query", "-W", "-f=${Package}\t${Version}\t${db:Status-Abbrev}\n"], 60)
    return [(p[0], p[1]) for line in out.splitlines()
            if len(p := line.split("\t")) == 3 and p[2].startswith("ii")]


def details(out: str) -> dict[str, str]:
    """The fields of `apt-cache show` or `winget show`."""
    found: dict[str, str] = {}
    for line in out.splitlines():
        if match := re.match(r"([A-Z][\w -]{1,30}):\s*(.*)", line):
            found.setdefault(match[1], match[2].strip())
    return found


def autostart_folder() -> Path:
    return Path.home() / ".config" / "autostart"


def startup() -> list[dict]:
    """The user's own programs that start at sign-in: {name, command, on}."""
    if sys.platform == "win32":
        import winreg

        found = []
        for path, on in ((RUN_KEY, True), (RUN_KEY + "MeMoOff", False)):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
                    for number in range(winreg.QueryInfoKey(key)[1]):
                        name, value, _ = winreg.EnumValue(key, number)
                        found.append({"name": name, "command": str(value), "on": on})
            except OSError:
                continue
        return found
    found = []
    folder = autostart_folder()
    for path in sorted(folder.glob("*.desktop")) if folder.is_dir() else []:
        lines = path.read_text("utf-8", errors="replace").splitlines()
        values = dict(line.split("=", 1) for line in lines if "=" in line)
        found.append({"name": path.name, "command": values.get("Exec", ""),
                      "on": values.get("Hidden") != "true"})
    return found


def set_startup(name: str, on: bool) -> None:
    entry = next((e for e in startup() if e["name"] == name), None)
    if not entry or entry["on"] == on:
        return
    if sys.platform == "win32":
        import winreg

        source, goal = (RUN_KEY + "MeMoOff", RUN_KEY) if on else (RUN_KEY, RUN_KEY + "MeMoOff")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, goal) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, entry["command"])
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, source, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
        return
    path = autostart_folder() / name
    lines = [line for line in path.read_text("utf-8", errors="replace").splitlines()
             if not line.startswith("Hidden=")]
    if not on:
        lines.insert(lines.index("[Desktop Entry]") + 1 if "[Desktop Entry]" in lines else 0,
                     "Hidden=true")
    path.write_text("\n".join(lines) + "\n", "utf-8")


class Software(Feature):
    id = "software"
    title = "Software manager"
    summary = "Installed programs, updates, install and remove, and what starts with the system"
    group = "System"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.words = self.output = ""
        self.listed: list[tuple[str, str]] = []
        self.chosen: dict[str, str] = {}
        self.name = ""

    def change(self, action: str, name: str) -> str:
        code, out = run(command(action, name), 900)
        if code:
            raise FeatureError(out.strip()[-400:] or "The package manager failed.")
        self.listed = []
        return out.strip()[-4000:]

    def tools(self) -> list[Tool]:
        async def software_info(args: Args) -> str:
            import asyncio

            if not args.get("name"):
                apps = await asyncio.to_thread(installed.scan)
                return "\n".join(a["name"] for a in apps)[:4000]
            return (await asyncio.to_thread(run, command("info", args["name"]), 90))[1][:4000]

        async def install_software(args: Args) -> str:
            import asyncio

            return await asyncio.to_thread(self.change, "install", args["name"])

        async def remove_software(args: Args) -> str:
            import asyncio

            return await asyncio.to_thread(self.change, "remove", args["name"])

        word = {"type": "string"}
        return [
            Tool("software_info", "Installed programs, or details of one package.",
                 obj(name=word), Risk.LOW, software_info),
            Tool("install_software", "Install a package with the system's package manager.",
                 obj(["name"], name=word), Risk.HIGH, install_software),
            Tool("remove_software", "Remove a package with the system's package manager.",
                 obj(["name"], name=word), Risk.HIGH, remove_software),
        ]

    def page(self):
        wanted = self.words.lower()
        apps = [a for a in installed.scan() if wanted in a["name"].lower()]
        blocks = [
            form("search", "Search", field("words", "Program name", "text", self.words)),
            items([item(a["name"], a["about"][:120],
                        button("Details", "info", name=Path(a.get("path", "")).stem))
                   for a in apps[:SHOWN]], "No programs were found."),
        ]
        if not manager():
            blocks.append(note("No supported package manager was found (apt or winget)."))
        else:
            blocks.append(form("info", "Details",
                               field("name", "Package name", "text", self.name)))
            if self.chosen:
                c = self.chosen
                shown = [f"{k}: {c[k]}" for k in
                         ("Package", "Version", "Installed-Size", "Size", "Depends", "Publisher",
                          "Homepage", "Description", "Description-en") if c.get(k)]
                blocks += [text("\n".join(shown) or self.output[:3000]), buttons(
                    button("Official page", "website"),
                    button("What would be installed", "simulate"),
                    button("Install", "install",
                           "Install this program? The system may ask for your password."),
                    button("Uninstall", "uninstall", "Remove this program from the computer?"))]
            blocks.append(buttons(button("Check for updates", "updates"),
                                  button("List installed packages", "packages")))
            if self.listed:
                found = [p for p in self.listed if wanted in p[0].lower()]
                blocks.append(items([item(n, v, button("Details", "info", name=n))
                                     for n, v in found[:SHOWN]], "No programs were found."))
        if self.output:
            blocks.append(text(self.output))
        blocks.append(items(
            [item(e["name"], e["command"],
                  button("Disable", "startup", "Stop this program from starting by itself?",
                         name=e["name"], on=False) if e["on"]
                  else button("Enable", "startup", name=e["name"], on=True),
                  badge="On" if e["on"] else "Off") for e in startup()],
            "Nothing of yours starts with the system."))
        return blocks

    def act_search(self, args):
        self.words = str(args.get("words", "")).strip()

    def act_info(self, args):
        name = checked_name(args.get("name", ""))
        code, out = run(command("info", name), 90)
        if code or not out.strip():
            raise FeatureError("The package manager does not know that name.")
        self.name, self.chosen, self.output = name, details(out) or {"Package": name}, ""

    def _picked(self) -> str:
        if not self.name:
            raise FeatureError("Write the exact package name.")
        return self.name

    def act_website(self, _):
        page = self.chosen.get("Homepage", "")
        if not page.startswith(("http://", "https://")):
            page = f"https://duckduckgo.com/?q={quote_plus(self._picked() + ' official download')}"
        webbrowser.open(page)
        return {"output": page}

    def act_simulate(self, _):
        self.output = run(command("simulate", self._picked()), 120)[1].strip()[-4000:]

    def act_install(self, _):
        self.output = self.change("install", self._picked())
        return "Done."

    def act_uninstall(self, _):
        self.output = self.change("remove", self._picked())
        return "Done."

    def act_updates(self, _):
        self.output = run(command("updates"), 180)[1].strip()[-6000:]

    def act_packages(self, _):
        self.listed = packages()

    def act_startup(self, args):
        set_startup(str(args.get("name", "")), bool(args.get("on")))
        return "Saved."
