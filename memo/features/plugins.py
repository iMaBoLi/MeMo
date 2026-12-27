"""Plugins: other people's tools, each run as its own program. See docs/plugins.md.

A plugin never runs inside MeMo. It is started for one call, gets JSON on its input
and answers JSON; every call is approved like any other risky action.
"""

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import zipfile
from pathlib import Path

import httpx

from memo import __version__
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    field,
    form,
    heading,
    item,
    items,
    note,
)
from memo.tools.base import Args, Risk, Tool, obj

API = 1
PERMISSIONS = {"network": "Use the network", "notify": "Show messages in MeMo"}
EVENTS = ("reminder", "reply")
SECONDS, CPU_SECONDS, MEMORY = 30, 20, 1_000_000_000
LARGEST = 20_000_000
_ID = re.compile(r"[a-z][a-z0-9_]{1,30}")


def manifest(folder: Path) -> dict:
    """The plugin's description, checked. Raises FeatureError."""
    try:
        found = json.loads((folder / "plugin.json").read_text(encoding="utf-8"))
        name, version = str(found["id"]), str(found["version"])
        tools = found.get("tools", [])
        if not _ID.fullmatch(name):
            raise ValueError("the id must be lower-case letters, digits and _")
        if found.get("api") != API:
            raise ValueError(f"it needs plugin API {found.get('api')}; this MeMo has {API}")
        if set(found.get("permissions", [])) - set(PERMISSIONS):
            raise ValueError("it asks for an unknown permission")
        if set(found.get("events", [])) - set(EVENTS):
            raise ValueError("it listens to an unknown event")
        if not all(_ID.fullmatch(str(t["name"])) and t.get("description") for t in tools):
            raise ValueError("every tool needs a name and a description")
        if not (folder / "main.py").is_file():
            raise ValueError("main.py is missing")
        needs = str(found.get("memo", "0"))
        if [int(p) for p in needs.split(".")] > [int(p) for p in __version__.split(".")]:
            raise ValueError(f"it needs MeMo {needs} or newer")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise FeatureError(f"Not a usable plugin: {error}") from error
    return {**found, "id": name, "version": version, "tools": tools}


def _limits() -> None:  # Linux only, in the child before it starts
    import resource

    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))


def isolation(network: bool) -> list[str]:
    """A wrapper that takes the network away, where the system can."""
    if network or sys.platform != "linux" or not shutil.which("unshare"):
        return []
    wrapper = ["unshare", "--net", "--map-root-user"]
    ok = subprocess.run([*wrapper, "true"], capture_output=True).returncode == 0
    return wrapper if ok else []


def run(folder: Path, request: dict, network: bool = False) -> dict:
    python = sys.executable if not getattr(sys, "frozen", False) else shutil.which("python3")
    if not python:
        raise FeatureError("Python is needed to run plugins.")
    env = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "LANG") if key in os.environ}
    env |= {"HOME": str(folder), "PYTHONIOENCODING": "utf-8"}  # none of MeMo's secrets
    try:
        done = subprocess.run(
            [*isolation(network), python, "-I", str(folder / "main.py")],
            input=json.dumps(request), capture_output=True, text=True, encoding="utf-8",
            timeout=SECONDS, cwd=folder, env=env,
            preexec_fn=_limits if sys.platform == "linux" else None,
        )
    except subprocess.TimeoutExpired as error:
        raise FeatureError("The plugin took too long and was stopped.") from error
    if done.returncode:
        raise FeatureError(f"The plugin failed: {done.stderr.strip()[-300:]}")
    try:
        found = json.loads(done.stdout[-100_000:])
        return found if isinstance(found, dict) else {"result": str(found)}
    except ValueError as error:
        raise FeatureError("The plugin did not answer with JSON.") from error


class Plugins(Feature):
    id = "plugins"
    title = "Plugins"
    summary = "Add abilities made by others, with their permissions in your hands"
    group = "Automation"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.catalog: list[dict] = []

    def folder(self) -> Path:
        path = self.hub.data_dir / "data" / "plugins"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def state(self):
        return self.store({"on": [], "catalog": ""})

    def installed(self) -> list[dict]:
        found = []
        state = self.state().load()
        for folder in sorted(self.folder().iterdir()):
            try:
                plugin = manifest(folder)
            except FeatureError:
                continue
            revoked = state.get("revoked", {}).get(folder.name, [])
            found.append({**plugin, "folder": folder, "on": folder.name in state["on"],
                          "allowed": [p for p in plugin.get("permissions", [])
                                      if p not in revoked]})
        return found

    def unusable(self) -> list[tuple[str, str]]:
        """Plugins that are there but do not fit this MeMo, with the reason."""
        found = []
        for folder in sorted(self.folder().iterdir()):
            if folder.is_dir() and not folder.name.startswith("."):
                try:
                    manifest(folder)
                except FeatureError as error:
                    found.append((folder.name, str(error)))
        return found

    def install(self, source: Path) -> str:
        """From a folder or a zip file. It stays off until the user turns it on."""
        staging = self.folder() / ".new"
        shutil.rmtree(staging, ignore_errors=True)
        try:
            if source.is_dir():
                shutil.copytree(source, staging, symlinks=True)
            elif zipfile.is_zipfile(source):
                with zipfile.ZipFile(source) as archive:
                    if sum(one.file_size for one in archive.infolist()) > LARGEST:
                        raise FeatureError("The plugin is too large.")
                    archive.extractall(staging)  # zipfile drops "..", and absolute paths
                inner = list(staging.iterdir())
                if len(inner) == 1 and inner[0].is_dir():
                    inner[0].rename(staging.with_name(".inner"))
                    staging.rmdir()
                    staging.with_name(".inner").rename(staging)
            else:
                raise FeatureError("Choose a plugin folder or zip file.")
            if any(path.is_symlink() for path in staging.rglob("*")):
                raise FeatureError("A plugin may not contain links.")
            found = manifest(staging)
            target = self.folder() / found["id"]
            shutil.rmtree(target, ignore_errors=True)
            staging.rename(target)
            self.switch(found["id"], False)  # a new version is approved again
            return f"Installed {found['id']}."
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def switch(self, name: str, on: bool) -> None:
        state = self.state().load()
        state["on"] = [n for n in state["on"] if n != name] + ([name] if on else [])
        self.state().save(state)

    def get(self, name: str) -> dict:
        found = next((p for p in self.installed() if p["id"] == name), None)
        if not found:
            raise FeatureError("There is no such plugin.")
        return found

    def call(self, name: str, tool: str, args: dict) -> str:
        plugin = self.get(name)
        if not plugin["on"] or tool not in [t["name"] for t in plugin["tools"]]:
            raise FeatureError("That plugin is switched off.")
        allowed = plugin["allowed"]
        answer = run(plugin["folder"], {"api": API, "tool": tool, "args": args},
                     "network" in allowed)
        if "notify" in allowed and answer.get("notify"):
            self.hub.emit("reminder", text=f"{name}: {str(answer['notify'])[:300]}")
        return str(answer.get("result", ""))[:8000]

    def observe(self, kind, data) -> None:
        sender = str(data.get("text", "")).split(":")[0]
        if kind not in EVENTS or sender in self.state().load()["on"]:
            return  # a plugin's own message must not call it again
        for plugin in self.installed():
            if plugin["on"] and kind in plugin.get("events", []):
                request = {"api": API, "event": kind, "text": str(data.get("text", ""))[:2000]}
                threading.Thread(target=self._event, args=(plugin, request), daemon=True).start()

    def _event(self, plugin: dict, request: dict) -> None:
        allowed = plugin["allowed"]
        try:
            answer = run(plugin["folder"], request, "network" in allowed)
        except FeatureError:
            return
        if "notify" in allowed and answer.get("notify"):
            self.hub.emit("reminder", text=f"{plugin['id']}: {str(answer['notify'])[:300]}")

    def tools(self) -> list[Tool]:
        async def list_plugins(args: Args) -> str:
            lines = [f"{p['id']}.{t['name']}: {t['description']}"
                     for p in self.installed() if p["on"] for t in p["tools"]]
            return "\n".join(lines) or "No plugin is switched on."

        async def use_plugin(args: Args) -> str:
            try:
                arguments = json.loads(args.get("arguments") or "{}")
            except ValueError as error:
                raise FeatureError("The arguments must be JSON.") from error
            return await asyncio.to_thread(self.call, args["plugin"], args["tool"], arguments)

        word = {"type": "string"}
        return [
            Tool("list_plugins", "The abilities added by the user's plugins.", obj(), Risk.LOW,
                 list_plugins, parallel=True),
            Tool("use_plugin", "Run a plugin's tool; arguments is a JSON object as text.",
                 obj(["plugin", "tool"], plugin=word, tool=word, arguments=word), Risk.MEDIUM,
                 use_plugin),
        ]

    def page(self):
        blocks = [
            note("A plugin is a program on your computer. Only add ones you trust."),
            form("add", "Install", field("path", "Plugin folder or zip", "file")),
            form("add", "Install", field("path", "Plugin folder", "folder")),
        ]
        rows = []
        for plugin in self.installed():
            needs = ", ".join(plugin["allowed"]) or "-"
            name = plugin["id"]
            rows.append(item(
                f"{name} {plugin['version']}",
                f"{plugin.get('description', '')}\n{needs}",
                button("Turn off", "off", name=name) if plugin["on"]
                else button("Turn on", "on", "Allow this plugin with these permissions?",
                            name=name),
                button("Test", "test", "Run this plugin once?", name=name),
                button("Remove", "remove", "Delete this?", name=name),
                badge="On" if plugin["on"] else "Off"))
            for wanted in plugin.get("permissions", []):
                on = wanted in plugin["allowed"]
                rows.append(item(
                    f"{name} · {wanted}", "",
                    button("Revoke" if on else "Allow", "permit", name=name,
                           permission=wanted, on=not on),
                    badge="Allowed" if on else "Revoked"))
        rows += [item(name, why, badge="Incompatible") for name, why in self.unusable()]
        blocks += [items(rows, "No plugins yet."), heading("Marketplace"),
                   note("A catalogue is a web address with a list of plugins in JSON."),
                   form("browse", "Show", field("url", "Catalogue address",
                                                value=self.state().load()["catalog"]))]
        if self.catalog:
            blocks.append(items(
                [item(f"{one['id']} {one['version']}", one["description"],
                      button("Install", "fetch", "Download this plugin?", url=one["url"]))
                 for one in self.catalog], ""))
        return blocks

    def act_add(self, args):
        return self.install(Path(str(args.get("path", ""))))

    def act_permit(self, args):
        plugin = self.get(str(args.get("name")))
        wanted = str(args.get("permission"))
        state = self.state().load()
        revoked = set(state.setdefault("revoked", {}).get(plugin["id"], []))
        revoked.discard(wanted) if args.get("on") is True else revoked.add(wanted)
        state["revoked"][plugin["id"]] = sorted(revoked)
        self.state().save(state)
        return "Saved."

    def act_on(self, args):
        self.switch(self.get(str(args.get("name")))["id"], True)

    def act_off(self, args):
        self.switch(str(args.get("name")), False)

    def act_remove(self, args):
        plugin = self.get(str(args.get("name")))
        self.switch(plugin["id"], False)
        shutil.rmtree(plugin["folder"])

    def act_test(self, args):
        """In a copy and without the network, so a test cannot change the installed one."""
        plugin = self.get(str(args.get("name")))
        copy = self.folder() / ".test"
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(plugin["folder"], copy)
        try:
            answer = run(copy, {"api": API, "test": True}, False)
        finally:
            shutil.rmtree(copy, ignore_errors=True)
        return {"output": json.dumps(answer, ensure_ascii=False, indent=2)}

    def act_browse(self, args):
        url = str(args.get("url", "")).strip()
        if not url.startswith("https://"):
            raise FeatureError("The catalogue address must start with https://.")
        try:
            listed = httpx.get(url, timeout=20, follow_redirects=True).json()
            self.catalog = [{key: str(one[key])[:300]
                             for key in ("id", "version", "description", "url")}
                            for one in listed["plugins"][:100]]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            raise FeatureError("Could not read the catalogue.") from error
        self.state().save({**self.state().load(), "catalog": url})

    def act_fetch(self, args):
        url = str(args.get("url", ""))
        if not url.startswith("https://"):
            raise FeatureError("The catalogue address must start with https://.")
        target = self.folder() / ".download.zip"
        try:
            response = httpx.get(url, timeout=60, follow_redirects=True)
            response.raise_for_status()
            if len(response.content) > LARGEST:
                raise FeatureError("The plugin is too large.")
            target.write_bytes(response.content)
            return self.install(target)
        except httpx.HTTPError as error:
            raise FeatureError("Could not download the plugin.") from error
        finally:
            target.unlink(missing_ok=True)
