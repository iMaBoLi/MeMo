# Architecture

> Describes the first version; it may change as the open decisions are settled.

## Components

| Component | Responsibility | Choice |
|---|---|---|
| Phone client | Capture voice, show replies, collect confirmations | PWA (no app store needed) |
| Computer server | Authentication, receiving commands, running the agent loop | Python, FastAPI, WebSocket |
| Speech to text | Turn Persian speech into text | faster-whisper with a Persian Whisper model on the computer (default), or the browser's recognition |
| Assistant brain | Understand the request and choose a tool | Qwen3.5 4B served by llama.cpp, which MeMo downloads and runs itself; Gemini is optional |
| Tools | Do the work on the computer | One independent module per capability |
| Text to speech | Read replies aloud | Browser speech synthesis |

## Request flow

1. The user talks to the phone.
2. The phone sends each sentence (audio or text) to the computer over a secure channel.
3. Audio is transcribed on the computer and the text is shown to the user.
4. The model picks from the registered tools.
5. The tool's risk level is checked; if needed, the phone is asked to confirm.
6. The tool runs, the result is logged and returned.

## Folder layout

```
server/
  memo/
    api/       # communication with the phone
    core/      # agent loop and permissions
    llm/       # model providers
    tools/     # capabilities
  tests/
client/        # phone web app
docs/
```

## Principles

- Switching AI providers is a configuration change, not a change to core code.
- Adding a capability means adding a tool in `tools/`.
- Every tool declares its name, description, parameters, and risk level.

## Network access

No third-party app is required. The server listens on the home network with HTTPS, using a certificate it creates itself (phone browsers only allow the microphone over HTTPS). Requests from public addresses are refused. Access from outside the home is not supported.

## Speed

- Speech is transcribed by a small, fast model; the main model uses minimal thinking.
- Phone buttons for volume, media, and lock run tools directly, without the AI.

## Open decisions

- [ ] Computer operating system: Windows, Linux, or macOS?
- [ ] Phone: Android or iPhone?
- [x] AI: local models by default, Gemini as an option
- [ ] Monthly budget
- [x] Speech to text: local Whisper, with browser recognition as an option
- [x] Home network only, with no other app
