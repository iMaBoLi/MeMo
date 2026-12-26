import asyncio
import json

import httpx
import pytest

from memo.ai.client import LLMClient, LLMError
from memo.core.agent import MAX_STEPS, Agent
from memo.core.audit import AuditLog, redact
from memo.tools.base import Risk, Tool, obj


def tool_call(name, args):
    function = {"name": name, "arguments": json.dumps(args)}
    return {"content": None, "tool_calls": [{"id": "1", "type": "function", "function": function}]}


class FakeLLM:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.seen = []

    async def complete(self, messages, tools):
        self.seen.append(messages)
        return self.replies.pop(0)


def run_agent(tmp_path, risk, approve, llm):
    ran, asked = [], []

    async def run(args):
        ran.append(args)
        return "ok"

    async def confirm(name, args, level):
        asked.append(name)
        return approve

    async def notify(name, args):
        pass

    tools = {"act": Tool("act", "test", obj(), risk, run)}
    agent = Agent(llm, tools, AuditLog(tmp_path / "log"), "phone", confirm, notify)
    reply = asyncio.run(agent.handle("do it"))
    return reply, ran, asked


@pytest.mark.parametrize(
    "risk,approve,runs,asks",
    [(Risk.LOW, False, 1, 0), (Risk.HIGH, False, 0, 1), (Risk.MEDIUM, True, 1, 1)],
)
def test_permissions(tmp_path, risk, approve, runs, asks):
    llm = FakeLLM(tool_call("act", {}), {"content": "finished"})
    reply, ran, asked = run_agent(tmp_path, risk, approve, llm)
    assert (reply, len(ran), len(asked)) == ("finished", runs, asks)
    assert llm.seen[-1][-1]["role"] == "tool"


def test_unknown_tool_and_step_limit(tmp_path):
    llm = FakeLLM(*[tool_call("nope", {}) for _ in range(MAX_STEPS)])
    reply, ran, _ = run_agent(tmp_path, Risk.LOW, True, llm)
    assert "too many steps" in reply and not ran


def test_redaction():
    assert redact({"argv": ["login", "--password", "hunter2"]}) == {
        "argv": ["login", "--password", "***"]
    }
    assert "abc123" not in redact("token=abc123")
    assert "ghp_abcdefghijk" not in redact("push ghp_abcdefghijk")


def test_llm_client():
    def handler(request):
        if request.headers["authorization"] != "Bearer k":
            return httpx.Response(401)
        return httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}]})

    transport = httpx.MockTransport(handler)
    good = LLMClient("https://x.example/v1", "k", "m", transport)
    assert asyncio.run(good.complete([], []))["content"] == "hi"
    bad = LLMClient("https://x.example/v1", "wrong", "m", transport)
    with pytest.raises(LLMError, match="401"):
        asyncio.run(bad.complete([], []))


def test_provider_fields_are_sent_back(tmp_path):
    # Gemini rejects a tool result unless the call's thought signature is returned unchanged.
    reply = tool_call("act", {})
    reply["tool_calls"][0]["extra_content"] = {"google": {"thought_signature": "abc"}}
    llm = FakeLLM(reply, {"content": "ok"})
    run_agent(tmp_path, Risk.LOW, True, llm)
    assert (
        llm.seen[-1][-2]["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == "abc"
    )


def test_llm_retries_when_busy(monkeypatch):
    monkeypatch.setattr("memo.ai.client.RETRY_DELAYS", (0, 0))
    statuses = [429, 503, 200]

    def handler(request):
        return httpx.Response(statuses.pop(0), json={"choices": [{"message": {"content": "hi"}}]})

    llm = LLMClient("https://x.example", "k", "m", httpx.MockTransport(handler))
    assert asyncio.run(llm.complete([], []))["content"] == "hi" and not statuses


@pytest.mark.parametrize("status,text", [(429, ""), (403, ""), (400, "API key not valid")])
def test_next_key_is_used_when_one_fails(status, text):
    used = []

    def handler(request):
        key = request.headers["authorization"].removeprefix("Bearer ")
        used.append(key)
        if key == "a":
            return httpx.Response(status, text=text)
        return httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}]})

    llm = LLMClient("https://x.example", "a, b", "m", httpx.MockTransport(handler))
    for _ in range(2):
        assert asyncio.run(llm.complete([], []))["content"] == "hi"
    assert used == ["a", "b", "b"]  # stays on the key that works
