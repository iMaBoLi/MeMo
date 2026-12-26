# Setup

You need a computer (Windows, Linux, or macOS), a phone, and a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).

## Quick start

No other app is needed. The computer and the phone must be on the **same Wi-Fi or home network**.

1. **Computer:** download the project (`git clone https://github.com/iMaBoLi/MeMo.git`, or **Code → Download ZIP** on GitHub).
2. Run it:
   - Windows: double-click `start.bat`
   - Linux or macOS: `sh start.sh`
3. The first run installs what it needs, asks for your Gemini API keys, and shows a QR code.
4. Scan the QR code with the phone.
5. The browser warns about the certificate once: choose **Advanced → Proceed** (iPhone: **Show Details → visit this website**). MeMo creates its own certificate, which browsers cannot verify.
6. Tap the microphone and speak.

If Windows asks about the firewall, allow access on **private networks**.

The next time, just run `start.bat` or `sh start.sh`. The QR code is shown until a phone has connected; for a new one run `uv run memo pair phone` in `server/`.

If the computer's address changes (for example after restarting the router), pair again with that command. Reserving the address in your router's settings avoids this.

## Several API keys

Enter more than one key during setup, or add them later in `server/`:

```
uv run memo keys
```

Restart MeMo afterwards. When a key is rejected or rate limited, MeMo switches to the next one. Keys can also be written in `.env`, separated by commas: `LLM_API_KEY=key1,key2`. Gemini rate limits apply per Google Cloud project, so keys from the same project share one limit.

## Using the phone app

- **Gemini voice** (default) sends each sentence to Gemini for transcription. **Browser voice** uses the phone browser's own recognition and uses fewer Gemini requests.
- A sentence is sent after a short pause.
- The buttons above the text box (volume, media, lock) act immediately, without using the AI.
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
uv run memo setup            # enter the keys or pair the first phone
uv run memo keys             # add API keys
```

Executed actions are logged in `~/.memo/audit.log`; memories are in `~/.memo/memory.json`.

## Operating system notes

- **Linux:** volume needs `pactl`; typing, shortcuts, and media keys need `xdotool` and an X11 session (not Wayland).
- **macOS:** allow the terminal under Accessibility (keyboard) and Screen Recording (screen).

## Troubleshooting

- **The phone cannot open the page:** check that both are on the same Wi-Fi (not a guest network, no VPN on the phone) and that the firewall allows MeMo. If setup printed other addresses, try them.
- **HTTP 429:** every key reached its rate limit. Wait, add a key from another project, or check your plan in AI Studio.
- **Model not found (HTTP 404):** set `LLM_MODEL` in `.env` to a model listed in AI Studio.
- **Replies are slow or too simple:** `LLM_THINKING` in `.env` (`minimal`, `low`, `medium`, `high`) trades speed for reasoning.

Never forward MeMo's port on your router: it is meant for your home network only.
