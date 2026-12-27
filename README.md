<p align="center"><img src="docs/banner.svg" alt="MeMo" width="880"></p>

<p align="center">
  <img src="memo/ui/icon.svg" alt="MeMo icon" width="72"><br>
  <b>Version 1.1.0</b> · Windows 10/11 and Ubuntu 22.04+ · runs on your computer
</p>

A personal AI assistant for your computer: call its name, speak Persian, English or another language, and it does the job, using the mouse and keyboard when it has to. Both AI models run on the computer: no account, no usage limits.

<p align="center"><img src="docs/demo.gif" alt="A spoken command, the command panel, models, access and settings" width="810"></p>
<p align="center"><sub>The real window, with sample data.</sub></p>

## How it works

<p align="center"><img src="docs/how.svg" alt="A request goes through the speech model, the command model and a safety check" width="880"></p>

Typed commands skip the speech model.

## Toolbox

The **Toolbox** page holds the other tools: documents, data and spreadsheets, slides, pictures, audio and video, coding and Git, databases and web requests, meetings, translation, automation, backups, plugins and an agents team. Each page has a short "How to use this". **Control centre** lists models, agents and tools, and switches single tools off.

- **Live voice conversation**: talk back and forth and cut in while MeMo speaks.
- **Phone companion** (off until turned on): send commands and text from a phone on the same network. See [docs/SECURITY.md](docs/SECURITY.md).

## Run from the source

With [uv](https://docs.astral.sh/uv/) installed:

```bash
git clone https://github.com/iMaBoLi/MeMo.git
cd MeMo
uv sync
uv run memo
```

On Linux the desktop needs `xdotool` and `xclip`; `./build-linux.sh` lists and installs the rest. From the source, settings and data are kept in `portable/` (or the folder in `MEMO_DATA_DIR`).

## If something does not work

| Problem | What to do |
|---|---|
| "The model could not start" | Too little memory: choose a smaller model on **Models**; details are in `logs/engine.log` |
| A download fails | Check the connection and free disk space, then try again; it continues where it stopped |
| It does not hear you | Choose the microphone and sensitivity in **Settings** |
| A tool says it is switched off | **Access**, or **Toolbox**, **Control centre** |
| The phone cannot connect | Same network, the computer's firewall must allow port 8738, accept the certificate |
| Settings or data are damaged | **Toolbox**, **Diagnostics and recovery**: repair, restore or reset |
| Anything else | **Diagnostics and recovery**, **Report**: versions, health and the end of the log, without keys |

More: [plugins](docs/plugins.md), [security and privacy](docs/SECURITY.md), [state of the features](docs/STATUS.md), [licences](docs/LICENSES.md), [changes](CHANGELOG.md), [developing](docs/DEVELOPING.md).

## Screen control

<p align="center"><img src="docs/screen.svg" alt="MeMo looks at the screen, moves the mouse, clicks and looks again" width="880"></p>

For jobs inside a program or a web page, MeMo takes a picture of the screen, clicks, scrolls, drags or types, then looks again, until the job is done. Its window gets out of the way meanwhile.

- **Autopilot** (in **Settings**, on by default) lets the mouse and keyboard work without asking at each step. Turned off, clicks and typing ask first.
- **To stop it**, push the mouse into the top left corner of the screen. MeMo stops before its next mouse action.
- It is only as good as the command model. Small models miss buttons; use a larger one for long jobs.
- A custom model without vision cannot see the screen. On Linux this needs an X11 session.

## Build

<p align="center"><img src="docs/build.svg" alt="The build screen ticking off its steps" width="880"></p>

On Windows 10 or 11, open a terminal in the project folder and run:

```bat
powershell -ExecutionPolicy Bypass -File build.ps1 -Terminal
```

For a window with a **Build MeMo** button instead, use `-STA -File build.ps1` in place of `-File build.ps1 -Terminal`. Either way it installs what is missing (uv, Python, the libraries), runs the tests and builds MeMo, with an animated progress screen instead of tool output (that goes to a log file, shown only if something fails). Only an internet connection is needed. The built MeMo needs no other program: it ships the Visual C++ runtime, downloads its own AI engine, and on a Windows without WebView2 downloads and installs it.

On Ubuntu 22.04 or newer, run this in any terminal:

```bash
./build-linux.sh
```

It shows the same animated progress and writes the details to `build.log`. It works as a normal user (it asks for the password to install system packages) or as root, with or without a desktop. MeMo itself needs a desktop and does not run as root; after building in a plain root shell, give the folder to your user with `chown -R USER dist/MeMo`.

The result is the folder `dist/MeMo`; run `MeMo.exe` in it, on Windows and on Linux alike (each build runs only on the system that made it). Everything MeMo downloads or creates stays in that folder, so you can move the whole folder anywhere you can write to. Typing and keyboard control on Linux need an X11 session, not Wayland.

| Folder | Contents |
|---|---|
| `config` | `settings.json` |
| `data` | memory and other things you saved |
| `models` | the AI models (downloaded on first run) |
| `engine` | the program that runs them |
| `logs` | actions and errors |

## Use

<p align="center"><img src="docs/use.svg" alt="Saying a command or typing it" width="880"></p>

- Say the name first: «ممو، کروم رو باز کن», or "MeMo, open Chrome". For a while after a command the name is not needed.
- Press **Ctrl+K** to type a command from any page.
- Simple commands (open a common app or site, volume, media keys, lock, the time) run without the AI model, so they are immediate.
- On Windows, closing the window keeps MeMo listening next to the clock.
- **Models** picks and downloads models that suit the hardware. **Access** switches each kind of action on, to ask, or off.

## Models

The first screen recommends a pair for your hardware and lets you pick another. On **Models** you can switch, download without switching, or delete at any time.

### Which models for which computer

<p align="center"><img src="docs/computers.svg" alt="Bigger computers run bigger models" width="880"></p>

| Computer | Command model | Speech model (Persian / English) |
|---|---|---|
| Under 6 GB memory | Qwen3.5 0.8B | small / small |
| 6 GB or more | Qwen3.5 2B | Turbo Persian / small |
| 8 GB or more, and 8 cores or a 4 GB graphics card | Qwen3.5 4B | Turbo Persian / medium (8 cores), else small |
| 16 GB or more, and an 8 GB graphics card | Qwen3.5 9B | Turbo Persian / medium (8 cores), else small |

Low free disk space also lowers the recommendation. A graphics card (NVIDIA, AMD or Intel) speeds up the command model; speech recognition runs on the processor.

### Command models

<p align="center"><img src="docs/models.svg" alt="Command model names sliding past" width="880"></p>

20 models, smallest first. All of them can look at the screen. **Memory** is the computer's RAM. A graphics card is optional; **Graphics memory** is roughly what holds the whole model, for full speed.

| Model | Download | Memory | Graphics memory | Good for |
|---|---|---|---|---|
| Qwen3.5 0.8B | 740 MB | 4 GB | 4 GB | Smallest and fastest; often picks the wrong action |
| Qwen3.5 2B Uncensored | 1.9 GB | 6 GB | 4 GB | Does not refuse requests |
| Qwen3.5 2B | 1.9 GB | 6 GB | 4 GB | Light; fine for simple commands |
| Ministral 3 3B | 3.0 GB | 8 GB | 6 GB | Light, with reliable tool use |
| Qwen3.5 4B Uncensored | 3.4 GB | 8 GB | 6 GB | Does not refuse requests |
| Qwen3.5 4B | 3.4 GB | 8 GB | 6 GB | Balanced accuracy and speed |
| Gemma 4 E2B | 4.1 GB | 8 GB | 6 GB | Google's small model; quick and capable |
| Gemma 4 E4B | 6.0 GB | 8 GB | 8 GB | Good all-rounder with strong vision |
| Ministral 3 8B | 6.1 GB | 16 GB | 8 GB | Balanced, with reliable tool use |
| Qwen3.5 9B Uncensored | 6.5 GB | 16 GB | 8 GB | Does not refuse requests |
| Qwen3.5 9B | 6.6 GB | 16 GB | 8 GB | Most accurate; wants a graphics card |
| GLM-4.6V Flash | 8.0 GB | 16 GB | 12 GB | Built to read screens and use tools |
| Ministral 3 14B | 9.1 GB | 16 GB | 12 GB | Accurate mid-size model |
| Mistral Small 3.2 24B | 15.2 GB | 32 GB | 24 GB | Accurate and dependable |
| Qwen3.5 27B | 17.7 GB | 32 GB | 24 GB | Very accurate; wants 24 GB of graphics memory |
| Qwen3.6 27B | 17.7 GB | 32 GB | 24 GB | Excellent at multi-step work on the screen |
| Gemma 4 26B-A4B | 18.1 GB | 32 GB | 24 GB | Very capable and quick for its size |
| Gemma 4 31B | 19.5 GB | 32 GB | 24 GB | Google's strongest; wants a large graphics card |
| Qwen3.5 35B-A3B | 22.9 GB | 32 GB | 32 GB | Largest; for powerful computers |
| Qwen3.6 35B-A3B | 23.0 GB | 32 GB | 32 GB | Newest large Qwen; strong at multi-step work |

The uncensored ones are [abliterated by huihui-ai](https://huggingface.co/huihui-ai). What MeMo may do, and what it asks about first, is the same with every model.

### Speech models

<p align="center"><img src="docs/speech.svg" alt="A voice wave turning into text" width="880"></p>

19 models. They run on the processor; no graphics card is needed.

| Model | Download | Memory | Languages | Good for |
|---|---|---|---|---|
| Whisper large-v3-turbo Persian | 820 MB | 6 GB | Persian | Tuned for Persian |
| Whisper tiny | 80 MB | 4 GB | Many | Tiny and instant; makes many mistakes |
| Whisper base | 150 MB | 4 GB | Many | Very light; fair in English |
| Whisper small | 490 MB | 4 GB | Many | Light and fast; weaker in Persian |
| Whisper medium | 1.5 GB | 8 GB | Many | General model, many languages |
| Whisper large-v3 | 3.1 GB | 16 GB | Many | Large general model; slow without an NVIDIA card |
| Whisper large-v3-turbo | 1.6 GB | 8 GB | Many | Accurate in many languages and fairly fast |
| Distil-Whisper large-v3 | 1.5 GB | 8 GB | English | English only; near large-v3 accuracy, much faster |
| Whisper tiny English | 80 MB | 4 GB | English | Tiny, English only |
| Whisper base English | 150 MB | 4 GB | English | Very light, English only |
| Whisper small English | 490 MB | 4 GB | English | Light and good in English |
| Whisper medium English | 1.5 GB | 8 GB | English | Accurate English |
| Whisper large-v2 | 3.1 GB | 16 GB | Many | Large general model; steady on quiet audio |
| Distil-Whisper small English | 340 MB | 4 GB | English | Very fast English |
| Distil-Whisper medium English | 790 MB | 8 GB | English | Fast, accurate English |
| Distil-Whisper large-v3.5 | 1.5 GB | 8 GB | English | The newest fast English model |
| Whisper large-v3-turbo Turkish | 1.6 GB | 8 GB | Turkish | Tuned for Turkish |
| Kotoba Whisper v2 Japanese | 1.5 GB | 8 GB | Japanese | Tuned for Japanese |
| Whisper small Egyptian Arabic | 490 MB | 4 GB | Arabic | Tuned for Egyptian Arabic |

### Your own models

<p align="center"><img src="docs/own.svg" alt="Model files dropping into the models folder" width="880"></p>

- On **Models**, add any GGUF model with tool calling, or any faster-whisper model, by its Hugging Face `owner/name`.
- Already downloaded the files of a model in these tables? Use **Choose a folder** or **Choose files** there.

## Languages

<p align="center"><img src="docs/languages.svg" alt="Greetings in several languages" width="880"></p>

The window can be shown in English or Persian (right to left): **Settings**, window language. What you say or type can be in any language of a speech model you downloaded; pick it in **Settings** (or on the first screen). The table of speech models above shows which languages each one covers.

## Handy commands

<p align="center"><img src="docs/commands.svg" alt="Timers, notes and screenshots" width="880"></p>

| Say or type | What happens |
|---|---|
| «تایمر ۱۰ دقیقه», «۲۰ دقیقه دیگه یادم بنداز آب بخورم» | A reminder, with a sound; it survives a restart |
| «یادداشت کن فردا نان بخر» | Saved in `data/notes.txt` |
| «اسکرین شات بگیر» | Saved in `data/screenshots` |
| «حالت کار» | Your own command from `config/commands.json` |

Press **Ctrl+K** (or type `/`) for the command panel: ready commands by group, completion with **Tab**, a mark that shows whether a command runs instantly or goes to the AI, pinned favorites (**Ctrl+D**), and several commands at once with **Shift+Enter**.

Your own commands open apps and web pages with one sentence:

```json
[{"say": ["حالت کار", "work mode"], "open": ["https://mail.google.com", "notepad"]}]
```

## Tasks, search and undo

- **Tasks** keeps a to-do list with priorities and due dates, and reminds you of what is due while MeMo is open. You can also ask for it: "add a task", "what is on my list".
- **Scheduled commands**, on the same page, run every day at a time or every few minutes, only while MeMo is open. They follow the same permissions and approvals as typed ones.
- MeMo can search your files by name, type, age and folder, and by the words inside text and Word (`.docx`) files.
- **History**, **File changes** takes back a file MeMo created, replaced or moved to the trash. It does nothing if you have changed the file since. The last 30 changes are kept; files over 10 MB are not copied.

## Local API

Off until you turn it on in **Settings**. Other programs on the same computer can then send commands, with the token copied from that page:

```bash
curl -H "Authorization: Bearer TOKEN" -d '{"text": "open the calculator"}' http://127.0.0.1:8737/command
curl -H "Authorization: Bearer TOKEN" http://127.0.0.1:8737/status
```

It accepts 30 requests a minute and refuses requests from web pages. Permissions apply, and actions that need approval still wait for you in the window. Any program that has the token can give MeMo commands, so keep it private.

## Developing the window

```bash
uv run python scripts/preview.py --ready
```

shows the window in a browser at `http://127.0.0.1:8765`, without loading any model.

## Settings

<p align="center"><img src="docs/settings.svg" alt="Switches and sliders" width="880"></p>

Everything is in `config/settings.json`, written with all options on the first run; you can edit it by hand. In **Settings** you can save a copy (without API keys) and load it again, on this or another computer.

## Safety

<p align="center"><img src="docs/safety.svg" alt="A risky action waiting for approval" width="880"></p>

- Risky actions ask first. For critical ones (shut down, delete or overwrite files, run programs) a simple «بله» is not enough: click Approve or say «تأیید».
- With **Autopilot** on, ordinary clicks and typing do not ask. These still do: typing into a terminal, the Run window or a window MeMo cannot identify; keys such as Delete or Win+R; and clicks on things like delete, buy, pay, send, install or password.
- MeMo judges a click by the model's own description of what it is clicking. It cannot verify what is really under the pointer, so watch it, or turn Autopilot off, where a wrong click would cost you.
- Text on the screen or on a web page could try to steer the model. It is told to treat it as data, which is not a guarantee.
- File tools stay inside your home folder and never touch MeMo itself.
- Do not run MeMo as administrator.

## Online mode (optional)

<p align="center"><img src="docs/online.svg" alt="Requests going to Gemini and back" width="880"></p>

Choose **Gemini** in Settings and enter one or more API keys, separated by commas. In this mode, what you ask, and pictures of the screen when MeMo looks at it, are sent to Google.

The window uses [Vazirmatn](https://github.com/rastikerdar/vazirmatn) and [Google Sans](https://github.com/googlefonts/googlesans), both under the SIL Open Font License (copies in `memo/ui/fonts`).
