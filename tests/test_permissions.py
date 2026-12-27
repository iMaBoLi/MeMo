
from memo.settings import permissions
from memo.tools import all_tools, control
from memo.tools.base import Risk, Tool
from memo.tools.memory import Memory
from memo.tools.notes import note_tools
from memo.tools.reminders import Reminders
from memo.tools.screen import screenshot_tool
from memo.tools.tasks import Tasks


def levels(**chosen):
    return {**{group.id: "normal" for group in permissions.GROUPS}, **chosen}


def test_every_tool_belongs_to_a_group(tmp_path):
    added = [*Memory(tmp_path / "m").tools(), *note_tools(tmp_path / "n")]
    added += [*Reminders(tmp_path / "r").tools(), screenshot_tool(tmp_path)]
    added += Tasks(tmp_path / "t").tools()
    names = {*all_tools(), "see_screen", *(tool.name for tool in added)}
    assert names == {tool for group in permissions.GROUPS for tool in group.tools}


def test_off_removes_and_ask_raises_but_never_lowers():
    tools = permissions.apply(all_tools(), levels(command="off", web="ask", power="ask"))
    assert "run_command" not in tools
    assert tools["open_url"].risk_for({"url": "https://a.b"}) == Risk.MEDIUM
    assert tools["power"].risk_for({"action": "shutdown"}) == Risk.HIGH


def test_do_not_ask_keeps_asking_only_for_critical_actions(monkeypatch):
    monkeypatch.setattr(control, "active_window", lambda: "notepad\nnotes")
    monkeypatch.setattr(control, "element_at", lambda x, y: "")

    async def run(args):
        return ""

    def tool(name, level):
        return Tool(name, "", {}, level, run)

    tools = {name: tool(name, level) for name, level in (
        ("open_app", Risk.HIGH), ("click", Risk.MEDIUM), ("type_text", Risk.HIGH),
        ("write_file", Risk.MEDIUM), ("trash_file", Risk.HIGH), ("power", Risk.HIGH))}
    found = control.only_critical(tools, True)

    def asks(tool_name, **args):
        return found[tool_name].risk_for(args) >= Risk.MEDIUM

    assert not asks("open_app", name="telegram")
    assert asks("open_app", name="poweroff") and asks("open_app", name="Uninstall Chrome")
    assert not asks("click", target="Next") and asks("click", target="Delete")
    assert not asks("type_text", text="hello") and asks("type_text", text="rm -rf /")
    assert not asks("write_file")
    assert control.only_critical(tools, False) is tools
