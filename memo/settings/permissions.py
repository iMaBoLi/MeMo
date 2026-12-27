"""Which kinds of action the user lets MeMo do.

Each group can be off, ask every time, normal (the tool's own risk level
decides), or always: run without asking. Only the user can choose "always";
nothing widens it on their behalf.
"""

from dataclasses import dataclass, replace

from memo.settings import config
from memo.tools.base import Args, Risk, Tool

# From the widest to the strictest.
LEVELS = ("always", "normal", "ask", "off")


@dataclass(frozen=True)
class Group:
    id: str
    title: str
    description: str
    tools: tuple[str, ...]


GROUPS = (
    Group("apps", "Open applications", "Start programs on this computer", ("open_app",)),
    Group("web", "Open web pages", "Open sites and searches in the browser", ("open_url",)),
    Group("info", "System information", "Read the system name and the time", ("system_info",)),
    Group("sound", "Sound and media", "Volume, play, pause, skip",
          ("set_volume", "media_control", "voice_conversation")),
    Group("lock", "Lock the screen", "Lock this computer", ("lock_screen",)),
    Group("power", "Power", "Shut down, restart, sleep, sign out", ("power",)),
    Group("display", "Screen brightness", "Make the screen brighter or darker",
          ("set_brightness",)),
    Group("windows", "Program windows", "Switch to, resize and close open windows",
          ("manage_window",)),
    Group("open", "Open files and folders", "Open them with their own program", ("open_path",)),
    Group("find", "Find files", "See file and folder names", ("search_files", "list_folder")),
    Group(
        "read",
        "Read files",
        "Open the contents of text files",
        ("read_file", "search_contents"),
    ),
    Group(
        "write",
        "Change files",
        "Create, replace, move, rename, trash",
        ("write_file", "move_file", "create_folder", "trash_file", "undo_change"),
    ),
    Group(
        "control",
        "Mouse and screen control",
        "Watch the screen and operate it",
        ("look_at_screen", "switch_monitor", "click", "click_text", "drag", "scroll", "wait",
         "wait_for_change"),
    ),
    Group("keyboard", "Keyboard", "Type text and press shortcuts", ("type_text", "press_keys")),
    Group(
        "screen",
        "See the screen",
        "Take a screenshot, to read or to keep",
        ("see_screen", "save_screenshot"),
    ),
    Group(
        "reminders",
        "Reminders",
        "Timers and reminders",
        ("set_reminder", "list_reminders", "cancel_reminder"),
    ),
    Group("notes", "Notes", "Write and read quick notes", ("add_note", "read_notes")),
    Group(
        "tasks",
        "Tasks",
        "Read and change the to-do list",
        ("add_task", "list_tasks", "finish_task"),
    ),
    Group(
        "clipboard",
        "Clipboard",
        "Read and write copied text",
        ("read_clipboard", "write_clipboard"),
    ),
    Group(
        "knowledge",
        "Documents and search",
        "Search your indexed documents and your computer",
        ("search_knowledge", "search_everything", "find_apps"),
    ),
    Group("launch", "Installed programs", "Start any installed program", ("launch_app",)),
    Group(
        "workflows",
        "Workflows",
        "Start your saved workflows",
        ("run_workflow", "open_workspace", "run_shortcut"),
    ),
    Group("browser", "Browser agent", "Operate web pages in MeMo's own browser",
          ("browser_open", "browser_read", "browser_click", "browser_fill", "browser_back")),
    Group("research", "Web search", "Send searches to the internet", ("web_search",)),
    Group("agents", "Agents team", "Let specialist agents work together", ("delegate",)),
    Group("projects", "Projects", "Read and change projects",
          ("project_report", "update_project")),
    Group("elements", "Window elements", "Read open windows and press their buttons",
          ("list_windows", "window_elements", "press_element", "fill_element")),
    Group("meaning", "Find by meaning", "Search inside your files by subject",
          ("find_by_meaning",)),
    Group("plugins", "Plugins", "Use the abilities of installed plugins",
          ("list_plugins", "use_plugin")),
    Group("reports", "Reports", "Write chart reports", ("make_report",)),
    Group("documents", "Documents", "Write, convert and compare documents and slides",
          ("create_document", "convert_document", "compare_documents", "create_presentation")),
    Group("data", "Data and spreadsheets", "Analyze data files and edit copies of Excel files",
          ("analyze_data", "check_spreadsheet", "edit_spreadsheet")),
    Group("media", "Audio and video", "Cut and join recordings, and speak text into files",
          ("media_edit", "speak_to_file")),
    Group("convert", "File conversion and backup", "Make converted copies and backups",
          ("convert_file", "backup_now")),
    Group("coding", "Coding and Git", "Read projects, propose code, run tests, commit and push",
          ("project_map", "propose_code_change", "run_tests", "git_info", "git_commit",
           "git_sync")),
    Group("terminal", "Terminal and sandbox", "Run command lines, and code in a sandbox",
          ("terminal", "sandbox_run")),
    Group("api", "API and databases", "Send web requests and read database files",
          ("http_request", "database_query")),
    Group("archive", "Archives", "Look at folder sizes, pack and extract archives",
          ("analyze_folder", "extract_archive", "compress_files")),
    Group("history", "Knowledge graph and timeline", "Look up connections and past events",
          ("connections", "search_timeline")),
    Group("activity", "Activity insights", "Sum up how MeMo was used",
          ("activity_report",)),
    Group("software", "Software", "See, install and remove programs",
          ("software_info", "install_software", "remove_software")),
    Group("network", "Network and cleanup", "Check the connection and measure what takes space",
          ("network_check", "cleanup_report")),
    Group("images", "Pictures", "Make and change pictures",
          ("make_image", "edit_image", "make_design")),
    Group("services", "Connected services", "Send text to services you connected",
          ("list_services", "send_to_service")),
    Group("command", "Run programs", "Any command, with arguments", ("run_command",)),
    Group("memory", "Memory", "Remember and forget facts", ("remember", "forget")),
)
# How the Access page sorts the groups; a group named in none is listed under "Other".
AREAS = {
    "Computer": ("apps", "launch", "windows", "info", "sound", "display", "lock", "power",
                 "software", "command", "terminal"),
    "Screen": ("control", "keyboard", "screen", "elements"),
    "Files": ("open", "find", "read", "write", "documents", "data", "media", "convert",
              "archive", "images", "meaning", "knowledge", "reports"),
    "Web": ("web", "research", "browser", "api", "network", "services"),
}
AREA_OF = {group: area for area, groups in AREAS.items() for group in groups}
_BY_TOOL = {tool: group.id for group in GROUPS for tool in group.tools}


def key(group: str) -> str:
    return f"ALLOW_{group.upper()}"


def load() -> dict[str, str]:
    saved = config.read_saved()
    levels = {}
    for group in GROUPS:
        value = saved.get(key(group.id), "normal")
        # A damaged value must not widen access.
        levels[group.id] = value if value in LEVELS else "off"
    return levels


def title_of(tool: str) -> str:
    """The name of the permission a tool needs, as shown on the Access page."""
    return next((group.title for group in GROUPS if tool in group.tools), "")


def level_of(levels: dict[str, str], tool: str) -> str:
    group = _BY_TOOL.get(tool)
    # A tool that belongs to no group is a mistake in the code: keep it off.
    return levels.get(group, "normal") if group else "off"


def apply(tools: dict[str, Tool], levels: dict[str, str]) -> dict[str, Tool]:
    """The tools that are allowed: "ask" raises their risk, "always" lowers it."""
    allowed = {}
    for name, tool in tools.items():
        level = level_of(levels, name)
        if level == "off":
            continue
        if level == "ask":

            def risk(args: Args, tool: Tool = tool) -> Risk:
                return max(Risk.MEDIUM, tool.risk_for(args))

            tool = replace(tool, risk=risk)
        elif level == "always":
            tool = replace(tool, risk=Risk.LOW)
        allowed[name] = tool
    return allowed
