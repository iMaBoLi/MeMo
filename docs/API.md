# API and tools

- [Local API](#local-api): for programs on the same computer
- [Phone companion API](#phone-companion-api): what the phone page uses
- [Plugins](#plugins)
- [Tools](#tools): what the command model can call

## Local API

Off until you turn it on in **Settings → Local API**, where the token is shown and can be
renewed. It listens on `127.0.0.1:8737` only, accepts 30 requests a minute and bodies up to 8 KB,
and refuses requests from web pages. Permissions apply; approvals are answered in the window only.

| Request | Body | Answer |
|---|---|---|
| `GET /status` | none | `200 {"status": "..."}` |
| `POST /command` | `{"text": "open the calculator"}` | `202 {"accepted": true}` |

Both need `Authorization: Bearer TOKEN`. The command is queued; the answer does not wait for it.

| Code | Meaning |
|---|---|
| 400 | No `text` |
| 401 | Missing or wrong token |
| 403 | The request came from a web page or used another host name |
| 404 | Unknown path |
| 409 | MeMo is not ready |
| 413 | Body too large |
| 429 | Too many requests |

```bash
curl -H "Authorization: Bearer TOKEN" http://127.0.0.1:8737/status
curl -H "Authorization: Bearer TOKEN" -d '{"text": "open the calculator"}' \
  http://127.0.0.1:8737/command
```

## Phone companion API

Off until turned on under **Toolbox → Phone companion**. HTTPS on port `8738`, private network
addresses only, 120 requests a minute per address, bodies up to 16 KB. The certificate is made by
your computer, so the phone asks you to accept it once. `GET /` serves the phone page.

| Request | Body | Answer |
|---|---|---|
| `POST /pair` | `{"code": "12345678", "name": "Phone"}` | `{"token": "..."}` |
| `GET /status` | none | `{"running": [...], "done": [...], "tasks": [...]}` |
| `POST /command` | `{"text": "..."}` | `202 {}` |
| `POST /send` | `{"text": "..."}`, put on the computer's clipboard | `{}` |
| `POST /disconnect` | `{}`, forgets this phone | `{}` |

All but `/pair` need the phone's `Authorization: Bearer` token. A pairing code works once, for
5 minutes, and is dropped after 5 wrong tries. A phone cannot approve a risky action.

## Plugins

Plugins add tools written by others. The format, the input and output of `main.py` and an example
are in [writing a plugin](plugins.md).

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
| `voice_conversation` | Turn the live voice conversation on or off. | `on` boolean | low |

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

### Documents and search (`ALLOW_KNOWLEDGE`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `search_knowledge` | Search the user's indexed documents. Answer from what it returns and name the file. | `query` string | low |
| `search_everything` | Search installed programs, indexed documents, file names, tasks, notes and past commands at once. | `query` string | low |
| `find_apps` | Search installed applications by name or purpose. | `query` string | low |

### Installed programs (`ALLOW_LAUNCH`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `launch_app` | Start an installed application found by find_apps. | `name` string | high |

### Workflows (`ALLOW_WORKFLOWS`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `run_workflow` | Start one of the user's saved workflows by name. values are name=value. | `name` string; `values`? array; `steps`? array | depends on the inputs |
| `open_workspace` | Restore a saved workspace: its programs and window places. | `name` string | medium |
| `run_shortcut` | Run a phrase the user defined for the program in front. | `say` string | depends on the inputs |

### Browser agent (`ALLOW_BROWSER`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `browser_open` | Open a web page in MeMo's browser and read it. Use for tasks that need several steps on websites. | `url` string | medium |
| `browser_read` | Read the current page again, with numbered elements. | — | low |
| `browser_click` | Click an element of the page by its number. | `number` integer (1–) | depends on the inputs |
| `browser_fill` | Type into a field of the page; enter=true submits. | `number` integer (1–); `value` string; `enter`? boolean | medium |
| `browser_back` | Go back to the previous page. | — | low |

### Web search (`ALLOW_RESEARCH`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `web_search` | Search the internet and read the best pages. | `query` string | low |

### Agents team (`ALLOW_AGENTS`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `delegate` | Give parts of a big job to specialists that work at the same time. Each task is 'agent: task' with agent one of researcher, files, coder, writer, reviewer; an entry 'then' makes the following ones wait for and see the earlier results. | `tasks` array | low |

### Projects (`ALLOW_PROJECTS`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `project_report` | Projects, their tasks and progress. | — | low |
| `update_project` | Create a project, add a task to it (due as YYYY-MM-DD), or set the percent done of task number n. | `project` string; `task`? string; `due`? string; `number`? integer (1–); `percent`? integer (0–100) | low |

### Window elements (`ALLOW_ELEMENTS`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `list_windows` | The open windows and their programs. | — | low |
| `window_elements` | The buttons and fields of a window, numbered. Prefer this to screenshots; if it finds nothing, look at the screen instead. | `window` string | low |
| `press_element` | Press an element from window_elements by number. | `number` integer (1–) | depends on the inputs |
| `fill_element` | Set the text of a field from window_elements. | `number` integer (1–); `value` string | medium |

### Find by meaning (`ALLOW_MEANING`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `find_by_meaning` | Find files about a subject when the exact words are not known. Use read_file on a result to summarize it. | `query` string | low |

### Plugins (`ALLOW_PLUGINS`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `list_plugins` | The abilities added by the user's plugins. | — | low |
| `use_plugin` | Run a plugin's tool; arguments is a JSON object as text. | `plugin` string; `tool` string; `arguments`? string | medium |

### Reports (`ALLOW_REPORTS`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `make_report` | Make a chart report of MeMo's activity and tasks. | `format`? string (html, png, pdf) | low |

### Documents (`ALLOW_DOCUMENTS`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `create_document` | Write a new Word, PDF, Markdown, text or HTML document from Markdown. The format follows the file name. An existing file is never replaced. | `path` string; `content` string; `toc`? boolean; `header`? string; `footer`? string | medium |
| `convert_document` | Convert a document to another format, on this computer. | `path` string; `to` string (docx, pdf, md, txt, html) | medium |
| `compare_documents` | Show what changed between two documents. | `old` string; `new` string | low |
| `create_presentation` | Make slides from a Markdown outline: '## title', '- point', 'Notes: ...', tables become charts when numeric. Saves .pptx or .pdf. | `path` string; `outline` string; `theme`? string (Midnight, Paper, Forest, Sunset) | medium |

### Data and spreadsheets (`ALLOW_DATA`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `analyze_data` | Look into a CSV, Excel or JSON file. Without a plan: columns, statistics, duplicates. With a plan (JSON text) {"where": [[col, op, value]], "group": col, "agg": ["sum", col], "sort": [col, "desc"], "limit": n}: the answer. | `path` string; `plan`? string | low |
| `check_spreadsheet` | Find errors and broken formulas in an Excel file. | `path` string | low |
| `edit_spreadsheet` | Set one cell (value or =formula) of an Excel file; saved as a new copy. | `path` string; `cell` string; `value` string; `sheet`? string | medium |

### Audio and video (`ALLOW_MEDIA`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `media_edit` | Cut (start/end in seconds), join with a second file, or extract the sound of an audio or video file. Saves a new file. | `path` string; `action` string (cut, join, extract_audio); `start`? integer; `end`? integer; `second`? string; `output`? string | medium |
| `speak_to_file` | Turn text into a spoken WAV file with the system voice. | `text` string; `path`? string | medium |

### File conversion and backup (`ALLOW_CONVERT`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `convert_file` | Convert an image, document, table, audio or video file on this computer. | `path` string; `to` string (png, jpg, webp, bmp, gif, tiff, ico, pdf, docx, md, txt, html, xlsx, csv, json, mp3, wav, m4a, flac, ogg, mp4, mkv, mov); `quality`? string (high, medium, low); `height`? integer (0–); `output`? string | medium |
| `backup_now` | Back up MeMo's settings and data to the chosen folder. | — | low |

### Coding and Git (`ALLOW_CODING`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `project_map` | The files of a code project, what they define and use. | `folder` string | low |
| `propose_code_change` | Propose the whole new content of one file of a project; the user sees the difference and applies it. | `folder` string; `file` string; `content` string | low |
| `run_tests` | Run the tests of a project. This runs the project's code. | `folder` string | high |
| `git_info` | Branch, changed files, recent commits of a Git repository. | `folder` string | low |
| `git_commit` | Commit every change of a repository with a message. | `folder` string; `message` string | high |
| `git_sync` | Push or pull (fast-forward only) a repository. | `folder` string; `way` string (push, pull) | high |

### Terminal and sandbox (`ALLOW_TERMINAL`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `terminal` | Run one shell command line (pipes work) and read its output. | `command` string | depends on the inputs |
| `sandbox_run` | Run Python, shell or JavaScript code in an isolated sandbox without network or access to the user's files. | `code` string; `language`? string (python, shell, javascript) | medium |

### API and databases (`ALLOW_API`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `http_request` | Send an HTTP request and read the answer. | `method` string (GET, POST, PUT, PATCH, DELETE); `url` string; `headers`? string; `body`? string | depends on the inputs |
| `database_query` | Read a SQLite database: its tables, or the result of a SELECT. | `path` string; `sql`? string | low |

### Archives (`ALLOW_ARCHIVE`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `analyze_folder` | Sizes by type and folder, and identical files. | `folder` string | low |
| `extract_archive` | Extract a ZIP or TAR into a new folder. | `path` string | medium |
| `compress_files` | Pack a file or folder into a ZIP. | `path` string | medium |

### Knowledge graph and timeline (`ALLOW_HISTORY`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `connections` | What a person, project or subject is connected to in the user's notes and documents, with the sources. | `name` string | low |
| `search_timeline` | Find past events (notes, tasks, documents, commands) by words and dates (YYYY-MM-DD). | `words`? string; `since`? string; `until`? string | low |

### Activity insights (`ALLOW_ACTIVITY`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `activity_report` | How MeMo was used today or in the last week. | `period`? string (day, week) | low |

### Software (`ALLOW_SOFTWARE`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `software_info` | Installed programs, or details of one package. | `name`? string | low |
| `install_software` | Install a package with the system's package manager. | `name` string | high |
| `remove_software` | Remove a package with the system's package manager. | `name` string | high |

### Network and cleanup (`ALLOW_NETWORK`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `network_check` | Check the network, DNS and the connection to a host; changes nothing. | `host`? string | low |
| `cleanup_report` | How much space temporary files and caches take; removes nothing. | — | low |

### Pictures (`ALLOW_IMAGES`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `make_image` | Make a picture from a description with the image engine. | `prompt` string; `purpose`? string (Picture, Icon, Wallpaper, Advertisement) | medium |
| `edit_image` | Change a picture and save a copy. Value: the width for Resize, the text for Watermark. | `path` string; `change` string (Resize, Convert to PNG, Convert to JPG, Grayscale, Rotate right, Watermark, Remove background, Upscale); `value`? string | medium |
| `make_design` | Make a poster, banner, cover or social post picture. | `title` string; `subtitle`? string; `action`? string; `color`? string; `kind`? string (Poster, Banner, Cover, Social post, Story) | medium |

### Connected services (`ALLOW_SERVICES`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `list_services` | The services the user has connected. | — | low |
| `send_to_service` | Send a text to a connected service. It leaves this computer, so the user is asked first. | `name` string; `text` string | high |

### Run programs (`ALLOW_COMMAND`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `run_command` | Run a program with arguments, for tasks no other tool covers. No shell is used: pipes and redirects do not work. Give the program and each argument separately. | `argv` array | high |

### Memory (`ALLOW_MEMORY`)

| Tool | What it does | Inputs | Risk |
|---|---|---|---|
| `remember` | Save a lasting preference or fact the user asks you to remember. | `fact` string | medium |
| `forget` | Delete a saved memory by its number. | `number` integer (1–) | medium |
