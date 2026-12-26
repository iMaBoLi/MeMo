# Setup

You need a computer (Windows, Linux, or macOS), a phone, and a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).

## Quick start

1. **Phone and computer:** install [Tailscale](https://tailscale.com/download) on both and sign in to the same account. The phone's microphone only works over HTTPS, and Tailscale provides it.
2. **Computer:** download the project (`git clone https://github.com/iMaBoLi/MeMo.git`, or **Code → Download ZIP** on GitHub).
3. Run it:
   - Windows: double-click `start.bat`
   - Linux or macOS: `sh start.sh`
4. The first run installs what it needs, asks for your Gemini key, and shows a QR code.
5. Scan the QR code with the phone, tap **Start live voice**, and speak.

**No QR code?** It is shown at every start until a phone connects. To get a new one at any time, open a second terminal in `server/` and run `uv run memo pair phone` while the server keeps running.

If Tailscale asks you to enable HTTPS, open the link it prints. The next time, just run `start.bat` or `sh start.sh`.

## Using the phone app

- **Gemini voice** (default) sends each sentence to Gemini for transcription. **Browser voice** uses the phone browser's own recognition and uses fewer Gemini requests.
- A sentence is sent after a short pause.
- Risky actions show a dialog; nothing happens until you approve it.
- **Stop** turns off the microphone and cancels running and waiting commands. An action the operating system has already performed cannot be undone.
- The screen must stay on and the page open while using live voice.
- Nearby voices or a TV can be picked up as commands; pause listening when you are not using it.

## Managing devices

Run inside `server/`:

```
uv run memo pair myphone     # new QR code for a phone
uv run memo devices          # list paired phones
uv run memo revoke myphone   # remove one
uv run memo setup            # enter the key or pair the first phone
```

Executed actions are logged in `~/.memo/audit.log`; memories are in `~/.memo/memory.json`.

## Operating system notes

- **Linux:** volume needs `pactl`; typing, shortcuts, and media keys need `xdotool` and an X11 session (not Wayland). If `tailscale serve` is denied, run `sudo tailscale set --operator=$USER` once.
- **macOS:** allow the terminal under Accessibility (keyboard) and Screen Recording (screen).

## Troubleshooting

- **HTTP 429:** the Gemini rate limit was reached. Wait, or check your plan in AI Studio.
- **Model not found (HTTP 404):** set `LLM_MODEL` in `.env` to a model listed in AI Studio.

Keep `MEMO_HOST=127.0.0.1`. Do not use `tailscale funnel`: it would expose your computer to the whole internet.
