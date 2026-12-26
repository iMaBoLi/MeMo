# Architecture

> Describes the first version; it may change as the open decisions are settled.

## Components

| Component | Responsibility | Choice |
|---|---|---|
| Microphone | Capture voice and cut it into sentences | sounddevice, energy-based detection (`audio.py`) |
| Window | First-run download, commands, confirmations, settings | pywebview (`ui/`, `controller.py`); packaged as `MeMo.exe` with PyInstaller |
| Background | Tray icon and single instance (`background.py`) | pystray (Windows) |
| Assistant | Queue commands, ask for confirmations, report events | `assistant.py` |
| Speech to text | Turn speech into text | faster-whisper with a Persian Whisper model |
| Assistant brain | Understand the request and choose a tool | Qwen3.5 served by llama.cpp, which MeMo downloads and runs itself; Gemini is optional |
| Tools | Do the work on the computer | One independent module per capability |

## Request flow

1. The user speaks into the computer's microphone.
2. Each sentence is transcribed on the computer. Sentences that do not call the name are ignored (`wake.py`).
3. The model picks from the registered tools.
4. The tool's risk level is checked; if needed, the user is asked to confirm.
5. The tool runs, the result is logged and shown.

## Folder layout

```
server/
  memo/
    core/      # agent loop, permissions, audit
    llm/       # model providers
    tools/     # capabilities
  tests/
docs/
```

## Principles

- Switching AI providers is a configuration change, not a change to core code.
- Adding a capability means adding a tool in `tools/`.
- Every tool declares its name, description, parameters, and risk level.
