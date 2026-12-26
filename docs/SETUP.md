# Setup

You need a computer (Windows, Linux, or macOS) and a phone. Both AI models run on the computer: no API key, no usage limits, and your voice does not leave your network.

| Job | Model | Download | Notes |
|---|---|---|---|
| Speech to text (Persian) | [Whisper large-v3-turbo Persian, int8](https://huggingface.co/MohammadBeigi/faster-whisper-large-v3-turbo-persian-int8), run by faster-whisper | about 0.8 GB | Fine-tuned for Persian; its author reports 8.8% word error rate on a FLEURS sample |
| Running commands | [Qwen3.5 4B](https://ollama.com/library/qwen3.5), run by Ollama | about 3.3 GB | Calls MeMo's tools and can read screenshots |

English speech uses Whisper `small`, downloaded the first time you use it.

**Recommended:** 8 GB of memory or more and about 8 GB of free disk. With less memory, set `LOCAL_MODEL=qwen3.5:2b` in `.env` (simpler, so it makes more mistakes). An NVIDIA GPU or Apple Silicon makes commands much faster; on a CPU alone, expect several seconds per command.

## Quick start

The start script installs everything, including [Ollama](https://ollama.com). The computer and the phone must be on the **same Wi-Fi or home network**.

1. **Computer:** download the project (`git clone https://github.com/iMaBoLi/MeMo.git`, or **Code → Download ZIP** on GitHub).
2. Run it:
   - Windows: double-click `start.bat`
   - Linux or macOS: `sh start.sh`
3. The first run installs what it needs, downloads the two models (about 4 GB), and shows a QR code.
4. Scan the QR code with the phone.
5. The browser warns about the certificate once: choose **Advanced → Proceed** (iPhone: **Show Details → visit this website**). MeMo creates its own certificate, which browsers cannot verify.
6. Tap the microphone and speak.

If Windows asks about the firewall, allow access on **private networks**.

The next time, just run `start.bat` or `sh start.sh`. The QR code is shown until a phone has connected; for a new one run `uv run memo pair phone` in `server/`.

If the computer's address changes (for example after restarting the router), pair again with that command. Reserving the address in your router's settings avoids this.

## Online mode (optional)

To use Gemini instead of the local models, set `MEMO_AI=gemini` in `.env` and add one or more keys in `server/`:

```
uv run memo keys
```

Restart MeMo afterwards. When a key is rejected or rate limited, MeMo switches to the next one. Keys can also be written in `.env`, separated by commas: `LLM_API_KEY=key1,key2`. Gemini rate limits apply per Google Cloud project, so keys from the same project share one limit.

## Using the phone app

- **Computer voice** (default) turns each sentence into text on your computer. **Browser voice** uses the phone browser's own recognition, which may send audio to the browser maker.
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
uv run memo setup            # download the models and pair the first phone
uv run memo keys             # add Gemini keys (online mode)
```

Executed actions are logged in `~/.memo/audit.log`; memories are in `~/.memo/memory.json`.

## Operating system notes

- **Linux:** volume needs `pactl`; typing, shortcuts, and media keys need `xdotool` and an X11 session (not Wayland).
- **macOS:** allow the terminal under Accessibility (keyboard) and Screen Recording (screen).

## Troubleshooting

- **The phone cannot open the page:** check that both are on the same Wi-Fi (not a guest network, no VPN on the phone) and that the firewall allows MeMo. If setup printed other addresses, try them.
- **A model does not download:** both come from the internet the first time (ollama.com and huggingface.co); try with a VPN.
- **Ollama is not installed automatically:** install it from [ollama.com/download](https://ollama.com/download), then start MeMo again.
- **The first command after a long pause is slow:** Ollama unloads idle models; set the system variable `OLLAMA_KEEP_ALIVE=1h` and restart Ollama.
- **HTTP 429 (online mode):** every key reached its rate limit. Wait, add a key from another project, or check your plan in AI Studio.
- **Model not found (HTTP 404, online mode):** set `LLM_MODEL` in `.env` to a model listed in AI Studio.
- **Online replies are slow or too simple:** `LLM_THINKING` in `.env` (`minimal`, `low`, `medium`, `high`) trades speed for reasoning.

Never forward MeMo's port on your router: it is meant for your home network only.
