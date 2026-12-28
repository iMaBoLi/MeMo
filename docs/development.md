# Build and develop

[Home](../README.md) · [Using MeMo](guide.md) · [Commands](commands.md) · [Recording](recording.md) · [Settings](settings.md) · [Models](models.md) · **Develop**

<img src="img/install.svg" width="840" alt="git clone, cd MeMo, uv sync, uv run memo">

## Run from the source

```bash
uv sync
uv run memo
```

Screen control on Ubuntu needs an X11 session.

## Build

Windows, in the terminal:

```bat
powershell -ExecutionPolicy Bypass -File build.ps1 -Terminal
```

With a window: `powershell -ExecutionPolicy Bypass -STA -File build.ps1`

Ubuntu (also installs the system packages): `./build-linux.sh`

The app is `dist/MeMo/MeMo.exe` (same name on Linux). Building again keeps `config`, `data`,
`models`, `engine` and `logs` next to it.

## Files

A built app keeps everything next to itself; from the source it is in `portable/`, or in
`MEMO_DATA_DIR`.

| Path | What |
| --- | --- |
| `config/settings.json` | Settings |
| `config/commands.json` | Your commands |
| `data/` | Memory and other saved things |
| `models/`, `engine/` | AI models and the program that runs them |
| `logs/memo.log`, `logs/audit.log` | Errors and actions |

## Code

| Folder | What |
| --- | --- |
| `memo/ui` | The window and the floating panel (HTML, CSS, JavaScript) |
| `memo/voice` | Microphone, wake name, speech |
| `memo/commands` | Ready-made commands |
| `memo/core` | The agent, recordings, chats, schedules |
| `memo/tools` | What the AI can do, and how risky it is |
| `memo/ai` | Models and the engine |
| `memo/system` | Windows and Linux specifics |

The version is in `memo/__init__.py` and `pyproject.toml`.
