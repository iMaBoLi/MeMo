import asyncio
import json

import httpx
import pytest

from memo.ai.client import LLMClient, LLMError
from memo.core.agent import MAX_STEPS, Agent
from memo.core.audit import AuditLog, redact
from memo.tools.base import Risk, Tool, ToolError, obj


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
    assert "paused" in reply and not ran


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


def calls(*names):
    return {
        "content": None,
        "tool_calls": [
            {"id": str(i), "type": "function", "function": {"name": name, "arguments": "{}"}}
            for i, name in enumerate(names)
        ],
    }


def make_agent(tmp_path, llm, tools):
    async def yes(*args):
        return True

    return Agent(llm, tools, AuditLog(tmp_path / "log"), "computer", yes, yes)


def test_independent_tools_run_together_and_others_in_order(tmp_path):
    events = []

    def tool(name, parallel):
        async def run(args):
            events.append(f"start {name}")
            await asyncio.sleep(0.01)
            events.append(f"end {name}")
            return name

        return Tool(name, "test", obj(), Risk.LOW, run, parallel=parallel)

    tools = {"a": tool("a", True), "b": tool("b", True), "c": tool("c", False)}
    llm = FakeLLM(calls("a", "b", "c"), {"content": "ok"})
    assert asyncio.run(make_agent(tmp_path, llm, tools).handle("do it")) == "ok"
    assert events == ["start a", "start b", "end a", "end b", "start c", "end c"]
    assert [m["content"] for m in llm.seen[-1] if m["role"] == "tool"] == ["a", "b", "c"]


def test_a_stopped_task_can_be_continued(tmp_path):
    started = []

    async def slow(args):
        started.append(True)
        await asyncio.sleep(10)

    tools = {"slow": Tool("slow", "test", obj(), Risk.LOW, slow)}
    llm = FakeLLM(calls("slow"), {"content": "finished"})
    agent = make_agent(tmp_path, llm, tools)

    async def scenario():
        task = asyncio.create_task(agent.handle("big job"))
        while not started:  # noqa: ASYNC110
            await asyncio.sleep(0.001)
        task.cancel()
        await asyncio.wait([task])
        assert agent.resumable
        return await agent.handle("ادامه بده.")

    assert asyncio.run(scenario()) == "finished"
    assert not agent.resumable
    resumed = llm.seen[-1]
    assert [m["role"] for m in resumed[1:5]] == ["user", "assistant", "tool", "user"]
    assert "Interrupted" in resumed[3]["content"]


def test_the_step_limit_pauses_the_task(tmp_path):
    async def run(args):
        return "ok"

    tools = {"act": Tool("act", "test", obj(), Risk.LOW, run)}
    llm = FakeLLM(*[calls("act") for _ in range(MAX_STEPS)], {"content": "all done"})
    agent = make_agent(tmp_path, llm, tools)
    assert "continue" in asyncio.run(agent.handle("long job"))
    assert asyncio.run(agent.handle("continue")) == "all done"


def test_an_approval_is_recorded(tmp_path):
    run_agent(tmp_path, Risk.HIGH, True, FakeLLM(tool_call("act", {}), {"content": "done"}))
    assert '"outcome": "approved"' in "".join(p.read_text() for p in tmp_path.iterdir())


def test_a_call_that_keeps_failing_is_not_repeated_forever(tmp_path):
    async def run(args):
        raise ToolError("broken")

    tools = {"act": Tool("act", "", obj(), Risk.LOW, run)}
    llm = FakeLLM(*[tool_call("act", {})] * 3, {"content": "gave up"})
    agent = make_agent(tmp_path, llm, tools)
    assert asyncio.run(agent.handle("try")) == "gave up"
    results = [m["content"] for m in llm.seen[-1] if m["role"] == "tool"]
    assert "Do not repeat" not in results[1] and "Do not repeat" in results[2]
