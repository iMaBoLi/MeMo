import json
import queue

import pytest

from memo.assistant import Assistant, spoken_answer
from memo.core.audit import AuditLog
from memo.tools.base import Risk, Tool, obj

CALL = {
    "content": None,
    "tool_calls": [
        {"id": "1", "type": "function", "function": {"name": "act", "arguments": json.dumps({})}}
    ],
}


class FakeLLM:
    async def transcribe(self, data, language):
        return {"quiet": "", "yes": "تأیید"}.get(data, f"heard {language}")

    async def complete(self, messages, tools):
        return {"content": "done"} if messages[-1]["role"] == "tool" else CALL


@pytest.fixture
def setup(tmp_path):
    ran, events = [], queue.Queue()

    async def run(args):
        ran.append(args)
        return "ok"

    tools = {"act": Tool("act", "test", obj(), Risk.HIGH, run)}
    assistant = Assistant(
        FakeLLM(), tools, AuditLog(tmp_path / "log"), lambda k, d: events.put((k, d))
    )

    def wait_for(kind):
        while True:
            got, data = events.get(timeout=5)
            if got == kind:
                return data

    return assistant, wait_for, ran


@pytest.mark.parametrize("approved,runs", [(True, 1), (False, 0)])
def test_confirmation(setup, approved, runs):
    assistant, wait_for, ran = setup
    assistant.command("do it")
    assistant.answer(wait_for("confirm")["id"], approved)
    assert wait_for("reply") == {"text": "done"}
    assert len(ran) == runs


def test_a_spoken_yes_approves(setup):
    assistant, wait_for, ran = setup
    assistant.recording("sentence")
    assert wait_for("transcript") == {"text": "heard Persian"}
    wait_for("confirm")
    assistant.recording("yes")
    wait_for("reply")
    assert len(ran) == 1


def test_noise_is_ignored(setup):
    assistant, wait_for, ran = setup
    assistant.recording("quiet")
    wait_for("idle")
    assert not ran


def test_risky_tools_are_not_quick_actions(setup):
    assistant, wait_for, ran = setup
    assistant.quick("lock")
    assert "not available" in wait_for("error")["text"]


@pytest.mark.parametrize(
    "text,answer",
    [("بله.", True), ("نه", False), ("yes, no", False), ("بله ولی بعدا انجامش بده", None)],
)
def test_spoken_answers(text, answer):
    assert spoken_answer(text) is answer


def test_only_sentences_with_the_name_run(tmp_path):
    events = queue.Queue()

    class Heard(FakeLLM):
        async def transcribe(self, data, language):
            return data

        async def complete(self, messages, tools):
            return {"content": messages[-1]["content"]}

    assistant = Assistant(
        Heard(), {}, AuditLog(tmp_path / "log"), lambda k, d: events.put((k, d)), names=["ممو"]
    )

    def replies(sentence):
        assistant.recording(sentence)
        seen = []
        while (event := events.get(timeout=5))[0] not in ("reply", "idle"):
            seen.append(event[0])
        return event[1].get("text"), seen

    assert replies("کروم رو باز کن") == (None, [])
    assert replies("ممو قفل کن") == ("قفل کن", ["wake", "transcript", "busy", "mission"])
    assert replies("صدا رو کم کن")[0] == "صدا رو کم کن"  # follow-up without the name
    assistant.stop()
    assert events.get(timeout=5)[0] == "stopped"
    assert replies("دوباره")[0] is None
    assistant.close()


def test_live_text_is_shown_while_speaking(setup):
    assistant, wait_for, ran = setup
    assistant.partial("half a sentence")
    assert wait_for("partial") == {"text": "heard Persian"}
    assert not ran


@pytest.mark.parametrize(
    "text,answer",
    [("بله", None), ("yes", None), ("تأیید می‌کنم", True), ("تایید نمی‌کنم", False), ("نه", False)],
)
def test_a_critical_action_needs_an_explicit_answer(text, answer):
    assert spoken_answer(text, critical=True) is answer
