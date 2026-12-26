"""Which steps on the screen are dangerous enough to ask about first.

Several signs are looked at together: what the model says it is clicking, the text the
system reports under the pointer, the program and title of the window, the keys, and
what is being typed. Each answer names its sign, so the question can say why.
The checks lean to asking; they cannot prove that a step is harmless.
"""

import re

from memo.tools.base import Risk

# Windows that run whatever is typed into them.
SHELLS = ("cmd", "powershell", "pwsh", "windowsterminal", "conhost", "terminal", "konsole",
          "xterm", "kitty", "alacritty", "command prompt", "terminator", "tilix")
RUN_DIALOGS = ("run", "اجرا")
# Programs and pages where one wrong step costs money, data or the system.
SENSITIVE = (
    "regedit", "registry editor", "diskpart", "disk management", "gparted", "partition",
    "group policy", "task scheduler", "uninstall", "installer", "setup wizard",
    "user account control", "firewall", "device manager", "services.msc", "فایروال",
    "keepass", "bitwarden", "1password", "password manager",
    "bank", "paypal", "checkout", "payment", "wallet", "metamask",
    "بانک", "پرداخت", "درگاه", "کیف پول",
)
MESSAGING = (
    "telegram", "whatsapp", "signal", "discord", "slack", "teams", "skype", "outlook",
    "thunderbird", "gmail", "messenger", "تلگرام", "ایتا", "eitaa", "bale", "rubika",
)
# Words on a button that may lose data, spend money or send something. English words
# match whole ("pay" is not in "display"); Persian ones also match inside longer forms.
_ENGLISH = (
    "delete", "remove", "erase", "format", "uninstall", "discard", "shut ?down", "restart",
    "reset", "wipe", "empty", "overwrite", "trash", "recycle bin", "buy", "pay", "purchase",
    "order", "checkout", "donate", "subscribe", "transfer", "withdraw", "send", "submit",
    "publish", "post", "share", "install", "allow", "accept", "authori[sz]e", "sign out",
    "log ?out", "password",
)
_PERSIAN = (
    "حذف", "پاک", "خرید", "پرداخت", "انتقال", "واریز", "برداشت", "ارسال", "انتشار", "نصب",
    "خاموش", "رمز", "فرمت", "سطل", "خروج از حساب",
)
CRITICAL = re.compile(
    rf"\b(?:{'|'.join(_ENGLISH)})(?:s|d|ed|ing)?\b|{'|'.join(_PERSIAN)}", re.IGNORECASE
)
# A window with one of these in its title is asking to destroy something.
DESTRUCTIVE_TITLE = re.compile(
    r"\b(?:delete|remove|erase|format|uninstall|empty|overwrite|replace)\b|حذف|پاک کردن",
    re.IGNORECASE,
)
CRITICAL_KEYS = (
    {"delete"}, {"cmd", "r"}, {"cmd", "x"}, {"ctrl", "alt", "t"}, {"enter", "shift"},
    {"ctrl", "enter"},
)
COMMANDS = re.compile(
    r"\brm\s+-\w*[rf]|\brmdir\s+/s|\bdel\s+/\w|\bformat\s+[a-z]:|\bmkfs|\bdd\s+if=|\bdiskpart\b"
    r"|\bshutdown\b.*(?:/[sr]\b|-[hr]\b|\bnow\b)|\breg\s+delete\b|\bremove-item\b"
    r"|\bgit\s+(?:push\s+(?:-f\b|--force)|reset\s+--hard|clean\s+-\w*f)|\bvssadmin\s+delete"
    r"|\bbcdedit\b|\bcipher\s+/w|\bchmod\s+-R\s+777|\bnet\s+user\b|\bsc\s+delete\b|:\(\)\s*\{"
    r"|(?:curl|wget|iwr|irm)\b[^\n]*\|\s*(?:sh|bash|iex)\b|\bdrop\s+(?:table|database)\b",
    re.IGNORECASE,
)

Verdict = tuple[Risk, str]
SAFE: Verdict = (Risk.LOW, "")


def _program_and_title(window: str) -> tuple[str, str]:
    program, _, title = window.lower().partition("\n")
    return program, title


def is_shell(window: str) -> bool:
    """An unknown window counts too: it might be one."""
    if not window:
        return True
    program, title = _program_and_title(window)
    return any(name in program for name in SHELLS) or title in RUN_DIALOGS


def is_sensitive(window: str) -> bool:
    return any(re.search(rf"(?<![a-z]){re.escape(name)}", window.lower()) for name in SENSITIVE)


def _is_messaging(window: str) -> bool:
    return any(name in window.lower() for name in MESSAGING)


def _is_card_number(text: str) -> bool:
    for found in re.findall(r"(?:\d[ -]?){13,19}", text):
        digits = [int(c) for c in found if c.isdigit()]
        doubled = (d * 2 - 9 if d > 4 else d * 2 for d in digits[-2::-2])
        if (sum(digits[-1::-2]) + sum(doubled)) % 10 == 0:
            return True
    return False


def click(target: str, window: str = "", element: str = "") -> Verdict:
    if CRITICAL.search(target):
        return Risk.HIGH, "target"
    if CRITICAL.search(element.replace("&", "")):  # "&" marks a button's shortcut letter
        return Risk.HIGH, "element"
    if is_sensitive(window) or DESTRUCTIVE_TITLE.search(_program_and_title(window)[1]):
        return Risk.HIGH, "window"
    return SAFE


def _typing_window(window: str) -> Verdict:
    if is_shell(window):
        return Risk.HIGH, "terminal" if window else "unknown_window"
    return SAFE


def keys(pressed: list[str], window: str) -> Verdict:
    combo = {str(key).lower() for key in pressed}
    if any(critical <= combo for critical in CRITICAL_KEYS):
        return Risk.HIGH, "keys"
    if (shell := _typing_window(window)) != SAFE:
        return shell
    if "enter" in combo and _is_messaging(window):
        return Risk.HIGH, "send"
    if combo & {"enter", "space"} and click("", window) != SAFE:
        return Risk.HIGH, "window"
    return SAFE


def typing(text: str, window: str) -> Verdict:
    if (shell := _typing_window(window)) != SAFE:
        return shell
    if COMMANDS.search(text):
        return Risk.HIGH, "command"
    if _is_card_number(text):
        return Risk.HIGH, "card"
    if "\n" in text and _is_messaging(window):
        return Risk.HIGH, "send"
    if is_sensitive(window):
        return Risk.HIGH, "window"
    return SAFE
