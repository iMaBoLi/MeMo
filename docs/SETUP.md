# Setup

You need a computer (Windows, Linux, or macOS), a phone, and an API key from an AI provider with an OpenAI-compatible API and tool calling.

## 1. On the computer

1. Install [Git](https://git-scm.com) and [uv](https://docs.astral.sh/uv/).
2. Get the project:
   ```
   git clone https://github.com/iMaBoLi/MeMo.git
   cd MeMo
   ```
3. Copy `.env.example` to `.env` and fill in `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL`.
4. Pair your phone. The token is shown only once:
   ```
   cd server
   uv run memo pair myphone
   ```
5. Start the server (as a normal user, not administrator/root):
   ```
   uv run memo serve
   ```

Linux volume control needs `pactl` (PulseAudio or PipeWire).

## 2. Secure access from the phone

The phone's microphone only works over HTTPS.

1. Install [Tailscale](https://tailscale.com/download) on the computer and the phone, signed in to the same account.
2. Enable HTTPS certificates for your tailnet (the next command prints a link if needed).
3. On the computer:
   ```
   tailscale serve --bg 8000
   ```
   It prints an address like `https://my-pc.example.ts.net`.

Keep `MEMO_HOST=127.0.0.1`. Do not use `tailscale funnel`: it would expose your computer to the whole internet.

## 3. On the phone

1. Open `https://<that address>/#token=<your token>` (Chrome on Android is recommended).
2. Tap **Start live voice**, allow the microphone, and speak. Each sentence is sent as soon as you pause.
3. Risky actions show a dialog; nothing happens until you approve it.
4. **Stop** turns off the microphone and cancels running and waiting commands. An action the operating system has already performed cannot be undone.

The screen must stay on and the page open while using live voice.

## Managing devices

```
uv run memo devices          # list paired phones
uv run memo revoke myphone   # remove one
```

Executed actions are logged in `~/.memo/audit.log`.
