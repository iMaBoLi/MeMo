# MeMo

A personal AI assistant for your computer: call its name, speak Persian or English, and it does the job. Both AI models run on the computer: no account, no usage limits.

## Build

On Windows 10 or 11, double-click `build.bat`. It installs what is missing (uv, Python, the libraries), runs the tests and builds MeMo. Only an internet connection is needed.

The result is the folder `server\dist\MeMo`; run `MeMo.exe` in it. Everything MeMo downloads or creates stays in that folder, so you can move the whole folder anywhere you can write to:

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

## Settings

Everything is in `config/settings.json`, written with all options on the first run; you can edit it by hand. In **Settings** you can save a copy (without API keys) and load it again, on this or another computer.

## Safety

- Risky actions always ask first. For critical ones (shut down, delete or overwrite files, type keys, run programs) a simple «بله» is not enough: click Approve or say «تأیید».
- Code decides what is risky, never the model, and no setting switches the question off.
- File tools stay inside your home folder and never touch MeMo itself.
- Do not run MeMo as administrator.

## Online mode (optional)

Choose **Gemini** in Settings and enter one or more API keys, separated by commas.
