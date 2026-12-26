import queue

from memo import permissions
from memo.assistant import Assistant
from memo.core.audit import AuditLog
from memo.tools import all_tools
from memo.tools.base import Risk, Tool, obj
from memo.tools.memory import Memory


def levels(**chosen):
    return {**{group.id: "normal" for group in permissions.GROUPS}, **chosen}


def test_every_tool_belongs_to_a_group(tmp_path):
    names = {*all_tools(), "see_screen", *(t.name for t in Memory(tmp_path / "m").tools())}
    assert names == {tool for group in permissions.GROUPS for tool in group.tools}


def test_off_removes_and_ask_raises_but_never_lowers():
    tools = permissions.apply(all_tools(), levels(command="off", web="ask", power="ask"))
    assert "run_command" not in tools
    assert tools["open_url"].risk_for({"url": "https://a.b"}) == Risk.MEDIUM
    assert tools["power"].risk_for({"action": "shutdown"}) == Risk.HIGH


def test_quick_buttons_obey_permissions(tmp_path):
    ran, events = [], queue.Queue()

    async def run(args):
        ran.append(args)
        return "ok"

    chosen = levels(lock="off")
    assistant = Assistant(
        None,
        {"lock_screen": Tool("lock_screen", "", obj(), Risk.LOW, run)},
        AuditLog(tmp_path / "log"),
        lambda kind, data: events.put((kind, data)),
        allowed=lambda tools: permissions.apply(tools, chosen),
    )
    assistant.quick("lock")
    assert events.get(timeout=5)[0] == "error" and not ran
    chosen["lock"] = "ask"
    assistant.quick("lock")
    kind, data = events.get(timeout=5)
    assert kind == "confirm"
    assistant.answer(data["id"], True)
    assert events.get(timeout=5)[0] == "confirm_closed"
    assert events.get(timeout=5)[0] == "done" and ran
    assistant.close()
