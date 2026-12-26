# MeMo

A personal AI assistant: speak to your **phone** and MeMo carries out the request on your **computer**.

> **Status:** first working version. See [docs/ROADMAP.md](docs/ROADMAP.md).

**Quick start:** run `start.bat` (Windows) or `sh start.sh` (Linux, macOS). Details: [docs/SETUP.md](docs/SETUP.md).

## Features

- Live voice in Persian or English, with both AI models running on your computer (no key, no limits)
- No other app needed: scan a QR code on the same Wi-Fi
- Instant buttons for volume, media, and lock
- Optional online mode with Gemini and several API keys
- Open apps and web pages, control volume and media, lock, shut down
- Find, read, write, and trash files
- Type text and press keyboard shortcuts
- Look at the screen and answer questions about it
- Remember your preferences
- Confirmation on the phone for risky actions

## Example requests

- "Open the browser and search for the weather in Tehran"
- "Turn the computer volume down"
- "Find yesterday's report file"
- "Shut down the computer" (asks for confirmation)

## How it works

```
Phone (voice) → speech to text → AI model → tools on the computer → reply
```

## Documentation

| File | Topic |
|---|---|
| [docs/SETUP.md](docs/SETUP.md) | Installation and use |
| [AGENTS.md](AGENTS.md) | Starting point for coding agents |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Architecture and technologies |
| [docs/CODING_RULES.md](docs/CODING_RULES.md) | Coding rules |
| [docs/SECURITY.md](docs/SECURITY.md) | Security rules |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Milestones and progress |
