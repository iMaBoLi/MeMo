# Configuration

- [Folders and files](#folders-and-files)
- [Settings](#settings)
- [Environment variables](#environment-variables)
- [Permissions](#permissions)

## Folders and files

A built app keeps its folders next to `MeMo.exe`. From the source they are in `portable/`.
`MEMO_DATA_DIR` chooses another place.

| Path | Contents |
|---|---|
| `config/settings.json` | Every setting; readable by its owner only |
| `config/commands.json` | Your own commands |
| `config/custom_models.json` | Models you added |
| `config/version.json` | The version of the data format |
| `data/memory.json` | What MeMo remembers |
| `data/reminders.json`, `data/notes.txt` | Reminders and notes |
| `data/<page>.json` | What each Toolbox page saves |
| `data/plugins/` | Installed plugins |
| `data/screenshots/`, `data/backups/`, `data/webview/` | Screenshots, copies, window cache |
| `models/`, `engine/` | Downloaded models and the program that runs them |
| `logs/memo.log`, `logs/audit.log`, `logs/engine.log` | Errors, actions, model engine |

## Settings

`config/settings.json` is a flat object of text values. It is written with every option on the
first start. An invalid value is ignored and the default is used; an invalid permission value
means `off`. **Settings → Settings file** saves a copy without API keys and loads one.

```json
{"MEMO_AI": "local", "THEME": "dark", "UI_LANGUAGE": "fa", "ALLOW_POWER": "off"}
```

### AI

| Key | Default | Values |
|---|---|---|
| `MEMO_AI` | `local` | `local` or `gemini` |
| `MEMO_LANGUAGE` | `Persian` | Spoken and typed language |
| `LOCAL_MODEL` | empty (recommended) | Command model id |
| `STT_MODEL` | empty (recommended) | Speech model id |
| `LOCAL_GPU` | `auto` | `auto`, `on`, `off` |
| `LLM_API_KEY` | empty | Gemini API keys, comma separated |

### Preferences

| Key | Default | Values | Meaning |
|---|---|---|---|
| `THEME` | `dark` | `dark`, `light`, `system` | Colors |
| `ACCENT` | `violet` | `violet`, `blue`, `green`, `rose`, `amber`, `cyan`, `custom` | Accent color |
| `TEXT_SIZE` | `normal` | `small`, `normal`, `large` | Text size |
| `ACCENT_COLOR` | `#7c6cff` | text | Used when the accent is custom |
| `GLASS` | `medium` | `off`, `low`, `medium`, `high` | How see-through panels are |
| `ANIMATIONS` | `on` | `on`, `reduced`, `off` | Motion in the window |
| `SIDEBAR` | `open` | `open`, `collapsed` | Side bar |
| `UI_LANGUAGE` | `en` | text | Window language (`en`, `fa` or an added one) |
| `WAKE_WORD` | `on` | `on`, `off` | Act only when called by name |
| `WAKE_NAME` | `ممو, میمو, MeMo` | text | Names, comma separated |
| `WAKE_SOUND` | `on` | `on`, `off` | Sound when the name is heard |
| `FOLLOW_UP` | `15` | `0`, `5`, `15`, `30`, `60` | Seconds without needing the name |
| `LIVE_TEXT` | `on` | `on`, `off` | Show words while speaking |
| `MIC_DEVICE` | empty | text | Microphone; empty is the system default |
| `MIC_SENSITIVITY` | `normal` | `low`, `normal`, `high` | Quietest level heard as speech |
| `PAUSE` | `normal` | `short`, `normal`, `long` | Pause that ends a sentence |
| `PLAN_FIRST` | `on` | `on`, `off` | The command model analyzes a request before acting |
| `STATUS_BAR` | `on` | `on`, `off` | The status box that stays above every program |
| `SPEECH_ACCURACY` | `balanced` | `fast`, `balanced`, `accurate` | Speech recognition effort |
| `MONITOR` | `1` | `1`, `2`, `3`, `4`, `5`, `6`, `7`, `8` | Screen MeMo works on |
| `AUTOPILOT` | `on` | `on`, `off` | Operate the screen without asking each step |
| `CRITICAL_CONFIRM` | `voice` | `voice`, `click` | How critical actions are approved |
| `CONFIRM_SECONDS` | `60` | `15`, `30`, `60`, `120` | How long an approval waits |
| `CLOSE_TO_TRAY` | `on` | `on`, `off` | Keep running when closed (Windows) |
| `AUTOSTART` | `off` | `on`, `off` | Start with Windows |
| `LOCAL_API` | `off` | `on`, `off` | Accept commands from local programs |
| `IDLE_UNLOAD` | `0` | `0`, `5`, `15`, `60` | Minutes before the model is unloaded; `0` never |

## Environment variables

An environment variable with the same name as an AI setting wins over `settings.json`.

| Variable | Meaning |
|---|---|
| `MEMO_DATA_DIR` | Where MeMo keeps its folders |
| `MEMO_AI`, `MEMO_LANGUAGE`, `LOCAL_MODEL`, `STT_MODEL`, `LOCAL_GPU` | As in the AI table |
| `STT_DEVICE` | Where speech recognition runs: `auto` (default), `cpu` or `cuda` |
| `LLM_API_KEY`, `GEMINI_API_KEY` | Online mode keys |
| `LLM_BASE_URL` | Another OpenAI-compatible address for online mode |
| `LLM_MODEL`, `TRANSCRIBE_MODEL`, `LLM_THINKING` | Online model names and reasoning effort |
| `MEMO_BROWSER` | Browser program for the browser agent |
| `MEMO_BROWSER_HEADLESS` | `1` hides that browser |
| `MEMO_PREVIEW_PORT` | Port of `scripts/preview.py`; default `8765` |

## Permissions

Each group on the **Access** page is stored as `ALLOW_<GROUP>` with `always`, `normal`, `ask` or `off`.
`always` runs the group's tools without asking, `normal` lets the risk of the tool decide; `ask` asks every time; `off` hides the tools from the
model. Otherwise a risky action runs without approval only for screen actions under
**Autopilot**. An imported settings file cannot set `always`. The tools of each group are listed in [API and tools](API.md#tools).

| Key | Group | Allows |
|---|---|---|
| `ALLOW_APPS` | Open applications | Start programs on this computer |
| `ALLOW_WEB` | Open web pages | Open sites and searches in the browser |
| `ALLOW_INFO` | System information | Read the system name and the time |
| `ALLOW_SOUND` | Sound and media | Volume, play, pause, skip |
| `ALLOW_LOCK` | Lock the screen | Lock this computer |
| `ALLOW_POWER` | Power | Shut down, restart, sleep, sign out |
| `ALLOW_DISPLAY` | Screen brightness | Make the screen brighter or darker |
| `ALLOW_WINDOWS` | Program windows | Switch to, resize and close open windows |
| `ALLOW_OPEN` | Open files and folders | Open them with their own program |
| `ALLOW_FIND` | Find files | See file and folder names |
| `ALLOW_READ` | Read files | Open the contents of text files |
| `ALLOW_WRITE` | Change files | Create, replace, move, rename, trash |
| `ALLOW_CONTROL` | Mouse and screen control | Watch the screen and operate it |
| `ALLOW_KEYBOARD` | Keyboard | Type text and press shortcuts |
| `ALLOW_SCREEN` | See the screen | Take a screenshot, to read or to keep |
| `ALLOW_REMINDERS` | Reminders | Timers and reminders |
| `ALLOW_NOTES` | Notes | Write and read quick notes |
| `ALLOW_TASKS` | Tasks | Read and change the to-do list |
| `ALLOW_CLIPBOARD` | Clipboard | Read and write copied text |
| `ALLOW_KNOWLEDGE` | Documents and search | Search your indexed documents and your computer |
| `ALLOW_LAUNCH` | Installed programs | Start any installed program |
| `ALLOW_WORKFLOWS` | Workflows | Start your saved workflows |
| `ALLOW_BROWSER` | Browser agent | Operate web pages in MeMo's own browser |
| `ALLOW_RESEARCH` | Web search | Send searches to the internet |
| `ALLOW_AGENTS` | Agents team | Let specialist agents work together |
| `ALLOW_PROJECTS` | Projects | Read and change projects |
| `ALLOW_ELEMENTS` | Window elements | Read open windows and press their buttons |
| `ALLOW_MEANING` | Find by meaning | Search inside your files by subject |
| `ALLOW_PLUGINS` | Plugins | Use the abilities of installed plugins |
| `ALLOW_REPORTS` | Reports | Write chart reports |
| `ALLOW_DOCUMENTS` | Documents | Write, convert and compare documents and slides |
| `ALLOW_DATA` | Data and spreadsheets | Analyze data files and edit copies of Excel files |
| `ALLOW_MEDIA` | Audio and video | Cut and join recordings, and speak text into files |
| `ALLOW_CONVERT` | File conversion and backup | Make converted copies and backups |
| `ALLOW_CODING` | Coding and Git | Read projects, propose code, run tests, commit and push |
| `ALLOW_TERMINAL` | Terminal and sandbox | Run command lines, and code in a sandbox |
| `ALLOW_API` | API and databases | Send web requests and read database files |
| `ALLOW_ARCHIVE` | Archives | Look at folder sizes, pack and extract archives |
| `ALLOW_HISTORY` | Knowledge graph and timeline | Look up connections and past events |
| `ALLOW_ACTIVITY` | Activity insights | Sum up how MeMo was used |
| `ALLOW_SOFTWARE` | Software | See, install and remove programs |
| `ALLOW_NETWORK` | Network and cleanup | Check the connection and measure what takes space |
| `ALLOW_IMAGES` | Pictures | Make and change pictures |
| `ALLOW_SERVICES` | Connected services | Send text to services you connected |
| `ALLOW_COMMAND` | Run programs | Any command, with arguments |
| `ALLOW_MEMORY` | Memory | Remember and forget facts |
