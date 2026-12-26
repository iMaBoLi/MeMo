"""Network intelligence: what the connection does, and how to find what is wrong with it.
Nothing in the system's settings is changed."""

import json
import re
import shutil
import socket
import statistics
import subprocess
import sys
import time
from pathlib import Path

import httpx

from memo.features.base import (
    Feature,
    FeatureError,
    chart,
    field,
    form,
    heading,
    item,
    items,
    note,
    text,
)
from memo.features.common import run, size, source
from memo.tools.base import Args, Risk, Tool, obj

REFERENCE = "one.one.one.one"
SPEED_URL = "https://speed.cloudflare.com/__down?bytes=10000000"
UPLOAD_URL = "https://speed.cloudflare.com/__up"
LOG_SIGNS = (
    (r"Temporary failure in name resolution|getaddrinfo|could not resolve|NXDOMAIN|DNS",
     "Name lookups (DNS) fail.", "Check the DNS server of the router or the computer."),
    (r"timed? ?out|ETIMEDOUT", "Connections time out.",
     "The server or the link is slow or blocked; test the destination below."),
    (r"Connection refused|ECONNREFUSED", "Connections are refused.",
     "Nothing listens on that port, or a firewall rejects it."),
    (r"Connection reset|ECONNRESET|broken pipe", "Connections are cut off.",
     "Look for a proxy, VPN or unstable Wi-Fi."),
    (r"Network is unreachable|No route to host|ENETUNREACH", "There is no route.",
     "Check that the network is connected and the gateway is set."),
    (r"certificate|SSL|TLS handshake", "Secure connections fail.",
     "Check the computer's date and time and any filtering software."),
    (r"link is down|disconnected|deauthenticat", "The link itself drops.",
     "Check the cable or the Wi-Fi signal and driver."),
)


def analyze_log(content: str) -> list[tuple[int, str, str, str]]:
    """(times seen, what, advice, an example line), most frequent first."""
    found = []
    for pattern, meaning, advice in LOG_SIGNS:
        lines = [line for line in content.splitlines() if re.search(pattern, line, re.I)]
        if lines:
            found.append((len(lines), meaning, advice, lines[-1].strip()[:200]))
    return sorted(found, reverse=True)


def counters() -> dict[str, tuple[int, int]]:
    """{interface: (bytes received, bytes sent)}."""
    if sys.platform == "win32":
        _, out = run(["netstat", "-e"], 15)
        found = re.search(r"Bytes\s+(\d+)\s+(\d+)", out)
        return {"all": (int(found[1]), int(found[2]))} if found else {}
    try:
        lines = Path("/proc/net/dev").read_text().splitlines()[2:]
    except OSError:
        return {}
    result = {}
    for line in lines:
        name, _, numbers = line.partition(":")
        values = numbers.split()
        if name.strip() != "lo":
            result[name.strip()] = (int(values[0]), int(values[8]))
    return result


def interfaces() -> list[tuple[str, str, str]]:
    """(name, state, addresses)."""
    if sys.platform != "win32" and shutil.which("ip"):
        try:
            done = subprocess.run(["ip", "-j", "addr"], capture_output=True, text=True,
                                  timeout=10)
            return [(i["ifname"], i.get("operstate", ""), ", ".join(
                f"{a['local']}/{a['prefixlen']}" for a in i.get("addr_info", [])))
                for i in json.loads(done.stdout)]
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
            pass
    try:
        addresses = {a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None)}
    except OSError:
        addresses = set()
    return [(socket.gethostname(), "", ", ".join(sorted(addresses)))]


def resolve(host: str) -> tuple[list[str], float]:
    started = time.monotonic()
    found = sorted({a[4][0] for a in socket.getaddrinfo(host, None)})
    return found, (time.monotonic() - started) * 1000


def probe(host: str, port: int = 443, tries: int = 8, wait: float = 3) -> dict:
    """Latency and loss from repeated TCP connections (needs no special rights)."""
    times = []
    for _ in range(tries):
        started = time.monotonic()
        try:
            with socket.create_connection((host, port), timeout=wait):
                times.append((time.monotonic() - started) * 1000)
        except OSError:
            pass
    return {"tries": tries, "lost": tries - len(times),
            "loss": round(100 * (tries - len(times)) / tries),
            "avg": round(statistics.mean(times), 1) if times else None,
            "min": round(min(times), 1) if times else None,
            "max": round(max(times), 1) if times else None,
            "jitter": round(statistics.pstdev(times), 1) if times else None}


def diagnose(host: str = REFERENCE, port: int = 443) -> list[str]:
    """Plain findings, from the link outwards. Changes nothing."""
    lines = []
    if not any(a and not a.startswith(("127.", "::1"))
               for _, _, found in interfaces() for a in found.split(", ")):
        return ["No network address: the computer is not connected."]
    try:
        addresses, ms = resolve(host)
        lines.append(f"DNS works: {host} → {addresses[0]} ({ms:.0f} ms)")
        if ms > 500:
            lines.append("DNS is slow: try another DNS server.")
    except OSError:
        by_address = probe("1.1.1.1", 443, 2)
        lines.append(f"DNS cannot look up {host}.")
        lines.append("The internet is reachable by address, so the DNS setting is the problem."
                     if by_address["avg"] else "Addresses are unreachable too: check the "
                     "router, cable or Wi-Fi.")
        return lines
    result = probe(host, port, 5)
    if result["avg"] is None:
        lines.append(f"Cannot connect to {host}:{port}: it is down, or a firewall blocks it.")
    else:
        lines.append(f"Connected to {host}:{port}: {result['avg']} ms, {result['loss']}% lost")
        if result["loss"]:
            lines.append("Some attempts are lost: the link is unstable.")
    return lines


def speed(transport=None) -> tuple[float, float]:
    """(download, upload) in megabit per second, measured against Cloudflare."""
    try:
        with httpx.Client(transport=transport, timeout=30) as client:
            started, count = time.monotonic(), 0
            with client.stream("GET", SPEED_URL) as reply:
                reply.raise_for_status()
                for block in reply.iter_bytes():
                    count += len(block)
                    if time.monotonic() - started > 8:
                        break
            down = count * 8 / 1e6 / max(time.monotonic() - started, 1e-3)
            data = bytes(2_000_000)
            started = time.monotonic()
            client.post(UPLOAD_URL, content=data).raise_for_status()
            up = len(data) * 8 / 1e6 / max(time.monotonic() - started, 1e-3)
    except httpx.HTTPError as error:
        raise FeatureError(f"The speed test failed: {str(error)[:200]}") from error
    return round(down, 1), round(up, 1)


def destination(value: str) -> tuple[str, int]:
    value = str(value).strip().removeprefix("https://").removeprefix("http://").split("/")[0]
    host, mark, port = value.rpartition(":")
    if not mark or not port.isdigit():
        host, port = value, "443"
    if not re.fullmatch(r"[\w.\-\[\]:]{1,200}", host) or not 0 < int(port) < 65536:
        raise FeatureError("Write a host name, or host:port.")
    return host.strip("[]"), int(port)


class Network(Feature):
    id = "network"
    title = "Network intelligence"
    summary = "Connection, speed, latency and help with network problems"
    group = "System"
    live = True

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.last: tuple[float, dict] = (0, {})
        self.history: list = []
        self.result = ""

    def rates(self) -> list[tuple[str, str]]:
        now, found = time.monotonic(), counters()
        before, self.last = self.last, (now, found)
        if not before[1]:
            return []
        gap = max(now - before[0], 1e-3)
        rows = [(name, max(0, got - before[1].get(name, (got, sent))[0]) / gap,
                 max(0, sent - before[1].get(name, (got, sent))[1]) / gap)
                for name, (got, sent) in found.items()]
        total = sum(r[1] for r in rows)
        self.history = [*self.history, [time.strftime("%S"), round(total / 1024, 1)]][-30:]
        return [(name, f"↓ {size(down)}/s   ↑ {size(up)}/s") for name, down, up in rows]

    def tools(self) -> list[Tool]:
        async def network_check(args: Args) -> str:
            import asyncio

            host, port = destination(args.get("host") or REFERENCE)
            return "\n".join(await asyncio.to_thread(diagnose, host, port))

        return [Tool("network_check",
                     "Check the network, DNS and the connection to a host; changes nothing.",
                     obj(host={"type": "string"}), Risk.LOW, network_check)]

    def page(self):
        rates = self.rates()
        blocks = [
            note("Tests contact the address you give (or one.one.one.one). Nothing in the "
                 "system is changed."),
            form("diagnose", "Check the connection"),
            form("test", "Test", field("host", "Host or host:port", "text")),
            form("speed", "Measure speed"),
        ]
        if self.result:
            blocks.append(text(self.result))
        blocks += [
            heading("Speed now"),
            items([item(name, value) for name, value in rates], "Measuring…"),
            chart("Download (KB/s)", self.history, "line"),
            heading("Interfaces"),
            items([item(name, addresses, badge=state.title() if state in ("UP", "DOWN") else "")
                   for name, state, addresses in interfaces()], "Nothing to show."),
            form("log", "Analyze", field("path", "Network log file", "file")),
        ]
        return blocks

    def act_diagnose(self, _):
        self.result = "\n".join(diagnose())

    def act_test(self, args):
        host, port = destination(args.get("host", ""))
        try:
            addresses, ms = resolve(host)
        except OSError:
            raise FeatureError("That name cannot be looked up.") from None
        r = probe(host, port)
        self.result = (f"{host}:{port}\nDNS: {', '.join(addresses[:4])} ({ms:.0f} ms)\n"
                       f"Latency: min {r['min']} / avg {r['avg']} / max {r['max']} ms, "
                       f"jitter {r['jitter']} ms\nPacket loss: {r['loss']}% "
                       f"({r['lost']}/{r['tries']})")

    def act_speed(self, _):
        down, up = speed()
        self.result = f"Download: {down} Mbit/s\nUpload: {up} Mbit/s"

    def act_log(self, args):
        content = source(args.get("path")).read_text("utf-8", errors="replace")[-2_000_000:]
        found = analyze_log(content)
        self.result = "\n\n".join(f"{n}× {meaning}\n{advice}\n{line}"
                                  for n, meaning, advice, line in found) \
            or "No known network problems are in this log."
