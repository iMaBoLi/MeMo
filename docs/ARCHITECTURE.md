# Architecture

MeMo is one Python program. It draws its window with [pywebview](https://pywebview.flowrl.com/)
from plain HTML, CSS and JavaScript, and talks to a language model over an OpenAI-compatible
API: a local [llama.cpp](https://github.com/ggml-org/llama.cpp) server, or Gemini.

```mermaid
flowchart TB
    UI["Window (memo/ui)"] <--> C[Controller]
    API[Local API and phone companion] --> C
    Mic["Microphone and wake word (memo/voice)"] --> A
    C --> A[Assistant: command queue and approvals]
    A --> G[Agent loop]
    G --> I["Instant commands (memo/commands)"]
    G <--> L[LLM client]
    L <--> E[llama.cpp server or Gemini]
    G --> P[Permissions and risk check]
    P --> T["Tools (memo/tools)"]
    C --> H[Hub]
    H --> F["Toolbox features (memo/features)"]
    F -- add tools --> P
    T --> S["Operating system (memo/system)"]
```

## Project structure

| Path | Role |
|---|---|
| `memo/__main__.py` | Start-up: logging, single instance, data migration, window, tray |
| `memo/controller.py` | Everything the window can call; setup, downloads, preferences, events |
| `memo/assistant.py` | Runs one command at a time on its own asyncio loop; spoken and clicked approvals |
| `memo/ai` | Model catalogue, custom models, downloads, hardware detection, engine, chat client |
| `memo/commands` | Simple commands without the model, the user's commands, the command library |
| `memo/core` | Agent loop, audit log, undo, schedules, atomic writes, local API, companion server |
| `memo/tools` | Built-in tools and the risk checks for screen actions |
| `memo/features` | One module per Toolbox page, plus the hub that joins them |
| `memo/voice` | Recording, sentence detection, speech recognition, wake word, speakers |
| `memo/system` | Windows and Linux specifics: clipboard, hotkeys, tray, overlays, speech output |
| `memo/settings` | Settings file, preferences, permissions, data migration |
| `memo/ui` | `index.html`, `app.js`, `toolbox.js`, `i18n.js`, the desktop companions (`overlay.*`) |
| `scripts` | Browser preview, build of the standalone app |
| `tests` | pytest suite |

## A command from start to reply

1. A sentence arrives from the microphone, the window, a schedule, the local API or a phone.
   Speech is turned into text first, and ignored if it does not start with the name.
2. `Assistant` queues it (at most five).
3. `Agent.handle` first tries, in order: continuing a paused task, the user's own commands, and a
   simple command matched without the model.
4. Otherwise it sends the history, the system prompt and the schemas of the allowed tools to the
   model.
5. For each tool the model asks for: the permission is checked again, the inputs are validated,
   and a medium or high risk waits for approval. Every run is written to the audit log.
6. Results go back to the model, with a new picture of the screen after screen actions, until it
   answers or reaches 40 steps.

## The window

pywebview exposes the public methods of `Controller` to JavaScript. The window polls
`Controller.poll()` for state and events; nothing is pushed into the page.
`scripts/preview.py` offers the same methods over HTTP so the window can be developed in a
browser.

## Features

Each feature subclasses `Feature` (`memo/features/base.py`). `page()` returns plain blocks that
`toolbox.js` draws, `act_<name>` handles buttons and forms, and `tools()` adds tools for the
model. `Hub` creates them all and forwards ticks, events, hotkeys, extra context and stricter
permissions. A failure in one feature is logged and does not stop the others.

## State on disk

Each feature keeps one JSON file in `data/`; a damaged file is renamed to `.bad` instead of being
overwritten. Settings live in `config/settings.json`. `memo/settings/migration.py` upgrades old
data once and keeps a copy. See [configuration](CONFIGURATION.md#folders-and-files).

## Outside processes

The llama.cpp server is downloaded once, checked against a pinned SHA-256 and started on a random
local port with a random key. Plugins and sandboxed code run as separate processes. Security
boundaries are described in [security and privacy](SECURITY.md).
