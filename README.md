<p align="center"><img src="docs/banner.svg" alt="MeMo" width="880"></p>

<p align="center">
  <img src="memo/ui/icon.svg" alt="MeMo icon" width="72"><br>
  <b>Version 1.0.1</b> · Windows 10/11 and Ubuntu 22.04+ · runs on your computer
</p>

A personal AI assistant for your computer: call its name, speak Persian or English, and it does the job. Both AI models run on the computer: no account, no usage limits.

<p align="center"><img src="docs/demo.gif" alt="A spoken command, the command panel, models, access and settings" width="810"></p>
<p align="center"><sub>The real window, with sample data.</sub></p>

## How it works

```mermaid
flowchart LR
  A([You say or type]) --> B[Speech model<br>turns voice into text]
  B --> C{Simple command?}
  C -- yes --> E[Runs at once]
  C -- no --> D[Command model<br>chooses the action]
  D --> F{Risky?}
  F -- yes --> G[Asks you first] --> E
  F -- no --> E
```

Typed commands skip the speech model.

## Build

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

- Say the name first: «ممو، کروم رو باز کن», or "MeMo, open Chrome". For a while after a command the name is not needed.
- Press **Ctrl+K** to type a command from any page.
- Simple commands (open a common app or site, volume, media keys, lock, the time) run without the AI model, so they are immediate.
- On Windows, closing the window keeps MeMo listening next to the clock.
- **Models** picks and downloads models that suit the hardware. **Access** switches each kind of action on, to ask, or off.

## Models

The first screen recommends a pair for your hardware and lets you pick another. On **Models** you can switch, download without switching, or delete at any time.

### Which models for which computer

| Computer | Command model | Speech model (Persian / English) |
|---|---|---|
| Under 6 GB memory | Qwen3.5 0.8B | small / small |
| 6 GB or more | Qwen3.5 2B | Turbo Persian / small |
| 8 GB or more, and 8 cores or a 4 GB graphics card | Qwen3.5 4B | Turbo Persian / medium (8 cores), else small |
| 16 GB or more, and an 8 GB graphics card | Qwen3.5 9B | Turbo Persian / medium (8 cores), else small |

Low free disk space also lowers the recommendation. A graphics card (NVIDIA, AMD or Intel) speeds up the command model; speech recognition runs on the processor.

### Command models

All can also look at the screen.

| Model | Download | Memory | Good for |
|---|---|---|---|
| Qwen3.5 0.8B | 0.7 GB | 4 GB | Smallest and fastest; often picks the wrong action |
| Qwen3.5 2B | 1.9 GB | 6 GB | Simple commands |
| Qwen3.5 4B | 3.4 GB | 8 GB | Balanced accuracy and speed |
| Qwen3.5 9B | 6.6 GB | 16 GB | Most accurate of the recommended ones |
| Qwen3.5 27B | 17.7 GB | 32 GB, 24 GB graphics memory | Very accurate |
| Qwen3.5 35B-A3B | 22.9 GB | 32 GB | The largest |
| Qwen3.5 2B Uncensored | 1.9 GB | 6 GB | Does not refuse requests |
| Qwen3.5 4B Uncensored | 3.4 GB | 8 GB | Does not refuse requests |
| Qwen3.5 9B Uncensored | 6.5 GB | 16 GB | Does not refuse requests |

The uncensored ones are [abliterated by huihui-ai](https://huggingface.co/huihui-ai). What MeMo may do, and what it asks about first, is the same with every model.

### Speech models

| Model | Download | Memory | Languages | Good for |
|---|---|---|---|---|
| Whisper large-v3-turbo Persian | 820 MB | 6 GB | Persian | The best choice for Persian |
| Whisper tiny | 80 MB | 4 GB | Many | Instant; many mistakes |
| Whisper base | 150 MB | 4 GB | Many | Very light; fair in English |
| Whisper small | 490 MB | 4 GB | Many | Light and fast; weaker in Persian |
| Whisper medium | 1.5 GB | 8 GB | Many | General use |
| Whisper large-v3-turbo | 1.6 GB | 8 GB | Many | Accurate and fairly fast |
| Whisper large-v3 | 3.1 GB | 16 GB | Many | Largest; slow without an NVIDIA card |
| Distil-Whisper large-v3 | 1.5 GB | 8 GB | English | Near large-v3 accuracy, much faster |

### Your own models

- On **Models**, add any GGUF model with tool calling, or any faster-whisper model, by its Hugging Face `owner/name`.
- Already downloaded the files of a model in these tables? Use **Choose a folder** or **Choose files** there.

## Languages

The window is in English. What you say or type can be in any language of a speech model you downloaded; pick it in **Settings** (or on the first screen). The table of speech models above shows which languages each one covers.

## Handy commands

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

## Settings

Everything is in `config/settings.json`, written with all options on the first run; you can edit it by hand. In **Settings** you can save a copy (without API keys) and load it again, on this or another computer.

## Safety

- Risky actions always ask first. For critical ones (shut down, delete or overwrite files, type keys, run programs) a simple «بله» is not enough: click Approve or say «تأیید».
- Code decides what is risky, never the model, and no setting switches the question off.
- File tools stay inside your home folder and never touch MeMo itself.
- Do not run MeMo as administrator.

## Online mode (optional)

Choose **Gemini** in Settings and enter one or more API keys, separated by commas.
