"""Integration hub: connections to services, and exactly what leaves this computer.

Nothing is sent on its own. Each sending is shown first and confirmed, stays within the
limits set for that connection, and is written down here.
"""

import ipaddress
import json
import time
from urllib.parse import urlsplit

import httpx

from memo.core.audit import redact
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    heading,
    item,
    items,
    note,
    text,
)
from memo.system.secrets import Vault
from memo.tools.base import Args, Risk, Tool, obj

LOCAL = "Local"
NETWORK = "Network"
METHODS = ["POST", "PUT"]
MAX_CHARS = 100_000
KEPT = 100


def reach(url: str) -> str:
    """Whether the address stays on this computer or home network."""
    host = (urlsplit(url).hostname or "").lower()
    if host == "localhost" or host.endswith((".local", ".localhost")):
        return LOCAL
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return NETWORK
    return LOCAL if address.is_private or address.is_loopback else NETWORK


class Integrations(Feature):
    id = "integrations"
    title = "Integration hub"
    summary = "Connect services, keep their tokens safe and see everything that is sent"
    group = "System"
    transport = None  # replaced in tests

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.waiting: tuple[str, str] | None = None  # (connection, data) shown, not sent

    def links(self):
        return self.store({})

    def log(self):
        return self.store([], "integrations-log")

    def vault(self) -> Vault:
        return Vault(self.hub.data_dir / "data" / "integrations-tokens.json")

    def record(self, name: str, ok: bool, what: str, sent: str = "") -> None:
        store = self.log()
        entry = {"at": time.strftime("%Y-%m-%d %H:%M"), "name": name, "ok": ok,
                 "what": str(redact(what))[:300], "sent": sent[:500]}
        store.save([entry, *store.load()][:KEPT])

    def find(self, name: str) -> dict:
        found = self.links().load().get(str(name))
        if not found:
            raise FeatureError("There is no connection with that name.")
        return found

    def change(self, name: str, **values) -> None:
        store = self.links()
        found = store.load()
        if name in found:
            found[name].update(values)
            store.save(found)

    def payload(self, name: str, data: str) -> tuple[dict, str]:
        """The connection and what would really be sent; refuses what is over its limits."""
        link = self.find(name)
        if not link["enabled"]:
            raise FeatureError("That connection is turned off.")
        data = str(data)
        if not data.strip():
            raise FeatureError("There is nothing to send.")
        if len(data) > link["max_chars"]:
            raise FeatureError("The text is longer than this connection allows.")
        if any(word.lower() in data.lower() for word in link["blocked"]):
            raise FeatureError("The text has a word that is never to be sent.")
        return link, str(redact(data))

    def headers(self, name: str, link: dict) -> dict:
        token = self.vault().get(name)
        if not token:
            return {}
        if link["url"].startswith("http:") and reach(link["url"]) != LOCAL:
            raise FeatureError("A token is not sent over plain http. Use https.")
        return {"Authorization": f"Bearer {token}"}

    def request(self, method: str, name: str, link: dict, body=None) -> int:
        try:
            with httpx.Client(transport=self.transport, timeout=20) as client:
                # Redirects are not followed: the data and token stay with this address.
                reply = client.request(method, link["url"], json=body,
                                       headers=self.headers(name, link))
        except httpx.HTTPError as error:
            self.record(name, False, str(error) or type(error).__name__)
            self.change(name, status="Not reachable")
            raise FeatureError("The service could not be reached.") from error
        return reply.status_code

    def send(self, name: str, data: str) -> str:
        link, data = self.payload(name, data)
        code = self.request(link["method"], name, link, {link["key"]: data})
        ok = 200 <= code < 300
        self.record(name, ok, f"HTTP {code}", data)
        self.change(name, status="Working" if ok else "Error")
        if not ok:
            raise FeatureError(f"The service answered with error {code}.")
        return f"Sent to {name}."

    def tools(self) -> list[Tool]:
        async def send(args: Args) -> str:
            import asyncio

            return await asyncio.to_thread(self.send, args["name"], args["text"])

        async def listed(_: Args) -> str:
            found = self.links().load()
            return "\n".join(f"{name} ({reach(c['url'])}, {'on' if c['enabled'] else 'off'})"
                             for name, c in found.items()) or "No connections."

        word = {"type": "string"}
        return [
            Tool("list_services", "The services the user has connected.", obj([]), Risk.LOW,
                 listed),
            Tool("send_to_service", "Send a text to a connected service. It leaves this "
                 "computer, so the user is asked first.",
                 obj(["name", "text"], name=word, text=word), Risk.HIGH, send),
        ]

    def page(self):
        found = self.links().load()
        vault = self.vault()
        blocks = [items([
            item(name,
                 f"{c['url']}\n{vault.how(name) or '—'}",
                 button("Check", "check", name=name),
                 button("Turn off" if c["enabled"] else "Turn on", "toggle", name=name),
                 button("Remove", "remove", "Delete this?", name=name),
                 badge=c["status"] if c["enabled"] else "Off")
            for name, c in found.items()], "No connections yet.")]
        if found:
            blocks.append(buttons(button(
                "Disconnect all", "disconnect",
                "Turn every connection off and delete all tokens?")))
        blocks += [
            heading("Add or change a connection"),
            form("save", "Save",
                 field("name", "Name", "text"),
                 field("url", "Address", "text", "https://"),
                 field("token", "Token or API key", "password"),
                 field("method", "Method", "select", "POST", METHODS),
                 field("key", "Name of the text field the service expects", "text", "text"),
                 field("max_chars", "Most characters per sending", "number", 2000),
                 field("blocked", "Words that are never sent (comma separated)", "text")),
        ]
        if found:
            blocks += [heading("Send"), form(
                "preview", "Show what will be sent",
                field("name", "Connection", "select", next(iter(found)), list(found)),
                field("text", "Text", "textarea"))]
        if self.waiting:
            name, data = self.waiting
            link = found.get(name)
            if link:
                lines = [f"{link['method']} {link['url']}"]
                if vault.how(name):
                    lines.append("Authorization: Bearer ***")
                lines += ["", json.dumps({link["key"]: data}, ensure_ascii=False, indent=2)]
                blocks += [note("This is exactly what leaves this computer:"),
                           text("\n".join(lines)),
                           buttons(button("Send now", "confirm"), button("Cancel", "cancel"))]
        entries = self.log().load()
        if entries:
            blocks += [heading("What was sent, and errors"), items([
                item(f"{e['at']} — {e['name']}", "\n".join(filter(None, (e["what"], e["sent"]))),
                     badge="Sent" if e["ok"] else "Error")
                for e in entries[:30]], ""), buttons(button("Clear the log", "clear"))]
        return blocks

    def act_save(self, args):
        name = " ".join(str(args.get("name", "")).split())[:40]
        url = str(args.get("url", "")).strip()
        parts = urlsplit(url)
        if not name:
            raise FeatureError("Give it a name.")
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
            raise FeatureError("The address must start with http:// or https://.")
        method = str(args.get("method", "POST"))
        if method not in METHODS:
            raise FeatureError("That is not available.")
        store = self.links()
        found = store.load()
        old = found.get(name)
        # A token stays with the address it was given for.
        if old and old["url"] != url:
            self.vault().delete(name)
        found[name] = {
            "url": url, "method": method, "enabled": True, "status": "Not checked",
            "key": str(args.get("key", "")).strip()[:40] or "text",
            "max_chars": max(1, min(MAX_CHARS, int(args.get("max_chars") or 2000))),
            "blocked": [w.strip() for w in str(args.get("blocked", "")).split(",")
                        if w.strip()][:50],
        }
        store.save(found)
        self.waiting = None
        if token := str(args.get("token", "")).strip():
            self.vault().set(name, token)
        return "Saved."

    def act_check(self, args):
        name = str(args.get("name", ""))
        link = self.find(name)
        if not link["enabled"]:
            raise FeatureError("That connection is turned off.")
        code = self.request("GET", name, link)
        # Any answer but a refusal of the token or a broken server means it is there.
        ok = code < 500 and code not in (401, 403)
        self.change(name, status="Working" if ok else "Error")
        if not ok:
            self.record(name, False, f"HTTP {code}")
        return f"HTTP {code}"

    def act_toggle(self, args):
        name = str(args.get("name", ""))
        self.change(name, enabled=not self.find(name)["enabled"])
        self.waiting = None

    def act_remove(self, args):
        name = str(args.get("name", ""))
        store = self.links()
        found = store.load()
        found.pop(name, None)
        store.save(found)
        self.vault().delete(name)
        self.waiting = None

    def act_disconnect(self, _):
        store = self.links()
        found = store.load()
        for name, link in found.items():
            link["enabled"] = False
            self.vault().delete(name)
        store.save(found)
        self.waiting = None
        return "Every connection is off and the tokens are deleted."

    def act_preview(self, args):
        name, data = str(args.get("name", "")), str(args.get("text", ""))
        self.waiting = None
        _, data = self.payload(name, data)
        self.waiting = (name, data)

    def act_confirm(self, _):
        if not self.waiting:
            raise FeatureError("It is no longer there.")
        waiting, self.waiting = self.waiting, None
        return self.send(*waiting)

    def act_cancel(self, _):
        self.waiting = None

    def act_clear(self, _):
        self.log().save([])
