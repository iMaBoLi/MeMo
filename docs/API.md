# API and tools

- [Local API](#local-api): for programs on the same computer
- [Phone companion API](#phone-companion-api): what the phone page uses
- [Plugins](#plugins)
- [Tools](#tools): what the command model can call

## Tools

The command model can call these. A `?` marks an optional input. **Low** risk runs at once;
**medium** and **high** ask first (screen actions follow the Autopilot setting). Each group is a
permission on the **Access** page, which can also set it to ask or off.

### Open applications (`ALLOW_APPS`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `open_app` | Open an application on the computer by its executable or application name. | `name` string | depends on the inputs |

### Open web pages (`ALLOW_WEB`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `open_url` | Open a web page or web search in the default browser. | `url` string | low |

### System information (`ALLOW_INFO`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `system_info` | Get the operating system and local time. | — | low |

### Sound and media (`ALLOW_SOUND`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `set_volume` | Set the computer's speaker volume. | `percent` integer (0–100) | low |
| `media_control` | Play or pause, skip, or mute media. | `action` string (play_pause, next, previous, mute) | low |

### Lock the screen (`ALLOW_LOCK`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `lock_screen` | Lock the computer's screen. | — | low |

### Power (`ALLOW_POWER`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `power` | Shut down, restart, put to sleep or sign out of the computer. | `action` string (shutdown, restart, sleep, sign_out) | high |

### Screen brightness (`ALLOW_DISPLAY`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `set_brightness` | Set the brightness of the built-in screen. | `percent` integer | low |

### Program windows (`ALLOW_WINDOWS`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `manage_window` | Switch to, minimize, maximize, restore or close a window. | `name` string, `action` string (focus, minimize, maximize, restore, close) | low; close: medium |

### Open files and folders (`ALLOW_OPEN`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `open_path` | Open a file or folder with its own program. | `path` string | low for folders and documents, else high |

### Find files (`ALLOW_FIND`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `search_files` | Find files in the home folder by part of the name. Optional: only one type such as 'pdf', only those changed in the last given days, only under one folder. | `query`? string; `type`? string; `days`? integer (1–); `folder`? string | low |
| `list_folder` | List a folder. Paths are relative to the home folder, for example 'Desktop'. | `path` string | low |

### Read files (`ALLOW_READ`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `read_file` | Read a text file. | `path` string | medium |
| `search_contents` | Find text files and Word documents that contain the given words, with the line found. | `query` string; `type`? string; `days`? integer (1–); `folder`? string | medium |

### Change files (`ALLOW_WRITE`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `write_file` | Create a text file, or replace one when overwrite is true. | `path` string; `content` string; `overwrite`? boolean | depends on the inputs |
| `move_file` | Move or rename a file or folder. | `path` string, `to` string | medium |
| `create_folder` | Make a new folder. | `path` string | low |
| `trash_file` | Move a file or folder to the trash. | `path` string | high |
| `undo_change` | Take back the last change made to a file: a new, replaced or trashed file. | — | medium |

### Mouse and screen control (`ALLOW_CONTROL`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `look_at_screen` | See the screen as it is now. Do this before operating anything on it. | — | medium |
| `switch_monitor` | Move to another monitor (1, 2, …) when what you need is not on the one shown. | `number` integer (1–8) | low |
| `click` | Click on the screen. x and y go from 0 (left, top) to 1000 (right, bottom). target says what is there, such as the text of the button. | `x` integer (0–1000); `y` integer (0–1000); `target` string; `button`? string (left, right, middle); `double`? boolean | depends on the inputs |
| `drag` | Hold the left button at x, y and release it at to_x, to_y (0 to 1000). | `x` integer (0–1000); `y` integer (0–1000); `to_x` integer (0–1000); `to_y` integer (0–1000); `target` string | depends on the inputs |
| `scroll` | Turn the mouse wheel at x, y (0 to 1000). Positive notches go down. | `x` integer (0–1000); `y` integer (0–1000); `notches` integer (-30–30) | medium |
| `wait` | Wait for something on the screen to finish loading. | `seconds` integer (1–30) | low |
| `wait_for_change` | Watch the screen until something changes, such as a download finishing or a reply arriving. Use it instead of looking again and again. | `seconds` integer (1–600) | low |

### Keyboard (`ALLOW_KEYBOARD`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `type_text` | Type text into the window that is currently active on the computer. | `text` string | high |
| `press_keys` | Press a keyboard shortcut in the active window, for example ["ctrl", "s"]. Modifiers: ctrl, alt, shift, cmd (the Windows key). | `keys` array | high |

### See the screen (`ALLOW_SCREEN`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `see_screen` | Take a screenshot and answer a question about what is on the computer's screen. | `question` string | medium |
| `save_screenshot` | Save a screenshot as a file, without looking at it. | — | low |

### Reminders (`ALLOW_REMINDERS`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `set_reminder` | Set a timer or reminder that goes off after some minutes. | `minutes` integer (1–10080); `text` string | low |
| `list_reminders` | List waiting reminders. | — | low |
| `cancel_reminder` | Cancel a reminder by its number in the list. | `number` integer (1–) | low |

### Notes (`ALLOW_NOTES`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `add_note` | Write down a note for the user. | `text` string | low |
| `read_notes` | Read the latest notes. | — | low |

### Tasks (`ALLOW_TASKS`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `add_task` | Add a to-do item. due is a date as YYYY-MM-DD; today is 2026-12-27. | `title` string; `priority`? string (high, normal, low); `due`? string | low |
| `list_tasks` | List unfinished tasks. | — | low |
| `finish_task` | Mark a task done, by its number in the list. | `number` integer (1–) | low |

### Clipboard (`ALLOW_CLIPBOARD`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `read_clipboard` | Read the text the user copied. | — | medium |
| `write_clipboard` | Put text on the clipboard so the user can paste it. | `text` string | low |

### Installed programs (`ALLOW_LAUNCH`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `find_apps` | Search installed applications by name or purpose. | `query` string | low |
| `launch_app` | Start an installed application found by find_apps. | `name` string | high |

### Run programs (`ALLOW_COMMAND`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `run_command` | Run a program with arguments, for tasks no other tool covers. No shell is used: pipes and redirects do not work. Give the program and each argument separately. | `argv` array | high |

### Memory (`ALLOW_MEMORY`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `remember` | Save a lasting preference or fact the user asks you to remember. | `fact` string | medium |
| `forget` | Delete a saved memory by its number. | `number` integer (1–) | medium |
