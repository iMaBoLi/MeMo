import asyncio

import pytest

from memo.commands import instant
from memo.core.agent import Agent
from memo.core.audit import AuditLog
from memo.tools.base import Risk, Tool, obj


@pytest.mark.parametrize(
    "text,tool,args",
    [
        ("کروم رو باز کن.", "open_app", {"name": "chrome"}),
        ("لطفاً سایت یوتیوب را باز کن", "open_url", {"url": "https://www.youtube.com"}),
        ("صدا رو بذار روی ۴۰", "set_volume", {"percent": 40}),
        ("set volume to 70%", "set_volume", {"percent": 70}),
        ("صدا رو قطع کن", "media_control", {"action": "mute"}),
        ("آهنگ بعدی", "media_control", {"action": "next"}),
        ("pause", "media_control", {"action": "play_pause"}),
        ("صفحه رو قفل کن", "lock_screen", {}),
        ("الان ساعت چنده؟", "system_info", {}),
    ],
)
def test_common_commands_need_no_model(text, tool, args):
    found = instant.match(text, "windows")
    assert (found.tool, found.args) == (tool, args)


@pytest.mark.parametrize(
    "text",
    [
        "کروم رو باز کن و برو به یوتیوب",
        "فایل گزارش رو باز کن",
        "صدا رو بذار روی ۴۰۰",
        "کامپیوتر رو خاموش کن",
        "do not lock the screen",
    ],
)
def test_anything_else_goes_to_the_model(text):
    assert instant.match(text, "windows") is None


class NoModel:
    async def complete(self, messages, tools):
        raise AssertionError("the model must not be asked")


def agent_for(tmp_path, risk, approve, allowed=dict):
    ran = []

    async def run(args):
        ran.append(args)
        return "ok"

    async def confirm(*_):
        return approve

    async def notify(*_):
        pass

    tools = {"lock_screen": Tool("lock_screen", "test", obj(), risk, run)}
    agent = Agent(
        NoModel(), tools, AuditLog(tmp_path / "log"), "pc", confirm, notify, allowed=allowed
    )
    return agent, ran


@pytest.mark.parametrize("risk,approve,runs", [(Risk.LOW, False, 1), (Risk.MEDIUM, False, 0)])
def test_instant_commands_follow_permissions(tmp_path, risk, approve, runs):
    agent, ran = agent_for(tmp_path, risk, approve)
    asyncio.run(agent.handle("قفل کن"))
    assert len(ran) == runs


def test_a_switched_off_action_stays_off(tmp_path):
    agent, ran = agent_for(tmp_path, Risk.LOW, True, allowed=lambda tools: {})
    assert "switched off" in asyncio.run(agent.handle("lock the screen"))
    assert not ran


def test_warm_up_sends_the_tools_and_asks_for_almost_nothing(tmp_path):
    seen = {}

    class Model:
        async def complete(self, messages, tools, max_tokens):
            seen.update(tools=tools, max_tokens=max_tokens)

    agent, _ = agent_for(tmp_path, Risk.LOW, True)
    agent._llm = Model()
    asyncio.run(agent.warm_up())
    assert seen["max_tokens"] == 1 and seen["tools"][0]["function"]["name"] == "lock_screen"
