"""API testing studio: requests, saved collections, variables, chains and checks."""

import json
import re
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

import httpx

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    field,
    form,
    item,
    items,
    note,
    text,
)
from memo.features.common import source, target
from memo.tools.base import Args, Risk, Tool, obj

METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]
MAX_SHOWN = 20000
VARIABLE = re.compile(r"\{\{\s*([\w.-]+)\s*\}\}")
SECRET = re.compile(r"authorization|api[-_]?key|token|secret|password|cookie", re.IGNORECASE)


def fill(value: str, variables: dict[str, str]) -> str:
    def found(match):
        if match[1] not in variables:
            raise FeatureError(f"The variable {match[1]} has no value.")
        return str(variables[match[1]])

    return VARIABLE.sub(found, value)


def pairs(value: str, separator: str) -> dict[str, str]:
    """Lines "name: value" or "name=value" as a mapping."""
    found = {}
    for line in str(value).splitlines():
        name, mark, rest = line.partition(separator)
        if mark and name.strip():
            found[name.strip()] = rest.strip()
    return found


def dig(data, path: str):
    """data.items.0.id in a JSON answer."""
    for part in path.split("."):
        if isinstance(data, list) and part.isdigit() and int(part) < len(data):
            data = data[int(part)]
        elif isinstance(data, dict) and part in data:
            data = data[part]
        else:
            raise KeyError(path)
    return data


def send(request: dict, variables: dict[str, str], transport=None) -> dict:
    method = str(request.get("method", "GET")).upper()
    if method not in METHODS:
        raise FeatureError("Choose GET, POST, PUT, PATCH or DELETE.")
    url = fill(str(request.get("url", "")).strip(), variables)
    if urlsplit(url).scheme not in ("http", "https"):
        raise FeatureError("The address must start with http:// or https://.")
    headers = pairs(fill(request.get("headers", ""), variables), ":")
    query = dict(parse_qsl(urlsplit(url).query, keep_blank_values=True))
    query.update(pairs(fill(request.get("query", ""), variables), "="))
    body = fill(request.get("body", ""), variables)
    if body and not any(k.lower() == "content-type" for k in headers):
        try:
            json.loads(body)
            headers["Content-Type"] = "application/json"
        except ValueError:
            pass
    started = time.monotonic()
    try:
        with httpx.Client(transport=transport, timeout=30, follow_redirects=False) as client:
            reply = client.request(method, url, params=query or None, headers=headers,
                                   content=body.encode() if body else None)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as error:
        raise FeatureError(f"The request failed: {str(error)[:200]}") from error
    try:
        data = reply.json()
    except ValueError:
        data = None
    return {"status": reply.status_code, "ms": round((time.monotonic() - started) * 1000),
            "headers": dict(reply.headers), "text": reply.text[:MAX_SHOWN], "json": data,
            "url": str(reply.request.url), "method": method, "size": len(reply.content)}


def check(tests: str, reply: dict) -> list[tuple[bool, str]]:
    """One check per line: "status 200", "time < 500", "body contains x",
    "json a.b == value", "header name contains x"."""
    results = []
    for line in (line.strip() for line in str(tests).splitlines()):
        if not line:
            continue
        passed = False
        try:
            if found := re.fullmatch(r"status (\d+)", line):
                passed = reply["status"] == int(found[1])
            elif found := re.fullmatch(r"time < (\d+)", line):
                passed = reply["ms"] < int(found[1])
            elif found := re.fullmatch(r"body contains (.+)", line):
                passed = found[1] in reply["text"]
            elif found := re.fullmatch(r"header (\S+) contains (.+)", line):
                passed = found[2] in reply["headers"].get(found[1].lower(), "")
            elif found := re.fullmatch(r"json (\S+) == (.+)", line):
                value = dig(reply["json"], found[1])
                passed = found[2] in (json.dumps(value, ensure_ascii=False), str(value))
        except KeyError:
            passed = False
        results.append((passed, line))
    return results


def scrub(request: dict) -> dict:
    """A request without keys and passwords, for sharing."""
    headers = "\n".join(
        f"{name}: {'{{' + name.lower().replace('-', '_') + '}}' if SECRET.search(name) else value}"
        for name, value in pairs(request.get("headers", ""), ":").items())
    return {**request, "headers": headers}


class ApiStudio(Feature):
    id = "api"
    title = "API testing"
    summary = "Send HTTP requests, save collections and run tests"
    group = "Studios"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.current = {"name": "", "method": "GET", "url": "", "headers": "", "query": "",
                        "body": "", "tests": "", "save": ""}
        self.reply: dict | None = None
        self.report = ""

    def data(self):
        return self.store({"requests": [], "variables": {}})

    def perform(self, request: dict, variables: dict) -> tuple[dict, list]:
        reply = send(request, variables)
        for name, path in pairs(request.get("save", ""), "=").items():
            try:
                variables[name] = str(dig(reply["json"], path))
            except KeyError:
                raise FeatureError(f"The answer has no {path} to keep.") from None
        return reply, check(request.get("tests", ""), reply)

    def run_all(self) -> str:
        """Every saved request in order; values kept by one are used by the next."""
        saved = self.data().load()
        if not saved["requests"]:
            raise FeatureError("No requests are saved yet.")
        variables = dict(saved["variables"])
        lines, failed = [], 0
        for request in saved["requests"]:
            try:
                reply, results = self.perform(request, variables)
            except FeatureError as error:
                failed += 1
                lines.append(f"✗ {request['name']}: {error}")
                break
            bad = [line for passed, line in results if not passed]
            failed += bool(bad)
            lines.append(f"{'✗' if bad else '✓'} {request['name']}: {reply['status']} "
                         f"in {reply['ms']} ms" + "".join(f"\n    failed: {b}" for b in bad))
        lines.append(f"{len(saved['requests'])} requests, {failed} failed")
        return "\n".join(lines)

    def tools(self) -> list[Tool]:
        def risk(args: Args) -> Risk:
            return Risk.MEDIUM if args.get("method", "GET") == "GET" else Risk.HIGH

        async def http_request(args: Args) -> str:
            import asyncio

            reply = await asyncio.to_thread(send, args, {})
            return f"{reply['status']} in {reply['ms']} ms\n{reply['text'][:3500]}"

        return [Tool("http_request", "Send an HTTP request and read the answer.",
                     obj(["method", "url"], method={"type": "string", "enum": METHODS},
                         url={"type": "string"}, headers={"type": "string"},
                         body={"type": "string"}), risk, http_request)]

    def page(self):
        r, saved = self.current, self.data().load()
        blocks = [form(
            "send", "Send",
            field("method", "Method", "select", r["method"], METHODS),
            field("url", "Address", "text", r["url"]),
            field("headers", "Headers, one per line", "textarea", r["headers"]),
            field("query", "Query, name=value per line", "textarea", r["query"]),
            field("body", "Body", "textarea", r["body"]),
            field("tests", "Tests, one per line", "textarea", r["tests"]),
            field("save", "Keep from the answer (name=json.path)", "textarea", r["save"]),
            field("name", "Save as", "text", r["name"]))]
        if self.reply:
            p = self.reply
            shown = json.dumps(p["json"], ensure_ascii=False, indent=2)[:MAX_SHOWN] \
                if p["json"] is not None else p["text"]
            head = "\n".join(f"{k}: {v}" for k, v in p["headers"].items())
            blocks += [text(f"{p['method']} {p['url']}\n{p['status']} · {p['ms']} ms · "
                            f"{p['size']} bytes\n\n{head}"), text(shown)]
        if self.report:
            blocks.append(text(self.report))
        blocks += [
            items([item(q["name"], f"{q['method']} {q['url']}",
                        button("Open", "open", name=q["name"]),
                        button("Remove", "remove", name=q["name"]))
                   for q in saved["requests"]], "No requests are saved yet."),
            form("run_all", "Run all"),
            form("variables", "Save variables",
                 field("variables", "Variables, name=value per line", "textarea",
                       "\n".join(f"{k}={v}" for k, v in saved["variables"].items()))),
            form("export", "Export collection",
                 field("path", "File name", "text", "collection.json")),
            form("import", "Import collection", field("path", "Collection file", "file")),
            note("Use {{name}} anywhere to insert a variable."),
        ]
        return blocks

    def act_send(self, args):
        self.current = {key: str(args.get(key, "")) for key in self.current}
        saved = self.data().load()
        if self.current["name"].strip():
            others = saved["requests"]
            names = [q["name"] for q in others]
            entry = dict(self.current)
            if entry["name"] in names:
                others[names.index(entry["name"])] = entry
            else:
                others.append(entry)
            self.data().save(saved)
        variables = dict(saved["variables"])
        self.reply, results = self.perform(self.current, variables)
        self.data().save({**saved, "variables": variables})
        self.report = "\n".join(f"{'✓' if ok else '✗'} {line}" for ok, line in results)
        return f"{self.reply['status']}"

    def act_open(self, args):
        found = next((q for q in self.data().load()["requests"]
                      if q["name"] == args.get("name")), None)
        if found:
            self.current = {**self.current, **found}
            self.reply, self.report = None, ""

    def act_remove(self, args):
        saved = self.data().load()
        saved["requests"] = [q for q in saved["requests"] if q["name"] != args.get("name")]
        self.data().save(saved)

    def act_variables(self, args):
        saved = self.data().load()
        saved["variables"] = pairs(args.get("variables", ""), "=")
        self.data().save(saved)
        return "Saved."

    def act_run_all(self, _):
        self.report = self.run_all()

    def act_export(self, args):
        saved = self.data().load()
        path = target(args.get("path"), Path.home() / "collection.json")
        variables = {k: "" if SECRET.search(k) else v for k, v in saved["variables"].items()}
        path.write_text(json.dumps({"requests": [scrub(q) for q in saved["requests"]],
                                    "variables": variables}, ensure_ascii=False, indent=1),
                        "utf-8")
        return {"message": "Saved.", "output": str(path)}

    def act_import(self, args):
        try:
            data = json.loads(source(args.get("path"), (".json",)).read_text("utf-8-sig"))
            requests = data.get("requests")
            if requests is None:  # a Postman collection
                requests = [_postman(one) for one in data["item"] if "request" in one]
            clean = [{key: str(q.get(key, "")) for key in self.current} for q in requests]
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise FeatureError("That is not a collection MeMo can read.") from error
        saved = self.data().load()
        saved["requests"] = [*saved["requests"], *clean][:200]
        saved["variables"].update({str(k): str(v) for k, v in data.get("variables", {}).items()
                                   } if isinstance(data.get("variables"), dict) else {})
        self.data().save(saved)
        return f"{len(clean)} requests imported."


def _postman(one: dict) -> dict:
    request = one["request"]
    url = request["url"]
    return {"name": one.get("name", ""), "method": request.get("method", "GET"),
            "url": url if isinstance(url, str) else url.get("raw", ""),
            "headers": "\n".join(f"{h['key']}: {h['value']}" for h in request.get("header", [])),
            "body": (request.get("body") or {}).get("raw", "")}
