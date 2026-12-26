# Architecture

> Describes the first version; it may change as the open decisions are settled.

## Components

| Component | Responsibility | Choice |
|---|---|---|
| Phone client | Capture voice, show replies, collect confirmations | PWA (no app store needed) |
| Computer server | Authentication, receiving commands, running the agent loop | Python, FastAPI, WebSocket |
| Speech to text | Turn Persian speech into text | Browser speech recognition first; Whisper later if needed |
| Assistant brain | Understand the request and choose a tool | Gemini (`gemini-helium`) through its OpenAI-compatible API |
| Tools | Do the work on the computer | One independent module per capability |
| Text to speech | Read replies aloud | Browser speech synthesis |

## Request flow

1. The user talks to the phone.
2. Speech is turned into text and shown to the user.
3. The text is sent to the computer over a secure channel.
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

## Remote access

**Tailscale**, so the computer is never exposed directly to the internet. Phone browsers require HTTPS for microphone access, which `tailscale serve` provides.

## Open decisions

- [ ] Computer operating system: Windows, Linux, or macOS?
- [ ] Phone: Android or iPhone?
- [x] AI provider: Gemini
- [ ] Monthly budget
- [ ] Speech to text: is browser recognition good enough, or is Whisper needed?
- [ ] Home network only, or from anywhere?
