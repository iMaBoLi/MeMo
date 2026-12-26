# MeMo

Version 1.0.0.

A personal AI assistant for your computer: call its name, speak Persian or English, and it does the job. Both AI models run on the computer: no account, no usage limits.

## Build

On Windows 10 or 11, double-click `build.bat` and press **Build MeMo** in the window that opens. It installs what is missing (uv, Python, the libraries), runs the tests and builds MeMo, showing each step. Only an internet connection is needed.

On Ubuntu 22.04 or newer, run this in a terminal on the desktop, without `sudo` (it asks for the password to install system packages):

```bash
./build-linux.sh
```

The result is the folder `server/dist/MeMo`; run `MeMo.exe` (on Linux, `MeMo`) in it. Everything MeMo downloads or creates stays in that folder, so you can move the whole folder anywhere you can write to. Typing and keyboard control on Linux need an X11 session, not Wayland.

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

| Command model | Download | Memory |
|---|---|---|
| Qwen3.5 0.8B / 2B / 4B / 9B | 0.7 to 6.6 GB | 4 to 16 GB |
| Qwen3.5 2B / 4B / 9B **Uncensored** | 1.9 to 6.5 GB | 6 to 16 GB |

There are also Qwen3.5 27B and 35B-A3B for powerful computers. The first screen lets you pick the command and speech models. On **Models** you can download one without switching to it, delete it, or add any GGUF or faster-whisper model from Hugging Face by its `owner/name`.

The uncensored ones are [abliterated by huihui-ai](https://huggingface.co/huihui-ai): they do not refuse requests. Choose them on the **Models** page. What MeMo may do, and what it asks about first, is the same with every model.

## Languages

The window is in English. What you say or type can be in any language of a speech model you downloaded; pick it in **Settings** (or on the first screen).

| Speech model | Languages |
|---|---|
| Whisper large-v3-turbo Persian | Persian |
| Distil-Whisper large-v3 | English |
| The other Whisper models | Persian, English, Arabic, Turkish, German, French and more, or detected automatically |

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
