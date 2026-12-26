# Setup

You need a computer (Windows, Linux, or macOS) with a microphone. Both AI models run on the computer: no API key, no usage limits, and your voice stays on it.

The **Models** page shows your computer's memory, processor, graphics card and free disk, marks the models that suit it, and downloads the one you pick. On a new installation MeMo chooses the recommended models by itself, from memory, processor cores, graphics memory, free disk, and spoken language.

| Command model | Download | Memory | Notes |
|---|---|---|---|
| Qwen3.5 0.8B | 0.7 GB | 4 GB | Fastest, often picks the wrong action |
| Qwen3.5 2B | 1.9 GB | 6 GB | Simple commands |
| Qwen3.5 4B | 3.4 GB | 8 GB | Balanced |
| Qwen3.5 9B | 6.6 GB | 16 GB | Most accurate, wants a graphics card |

| Speech model | Download | Memory | Notes |
|---|---|---|---|
| Whisper large-v3-turbo Persian | 0.8 GB | 6 GB | Tuned for Persian |
| Whisper small | 0.5 GB | 4 GB | Weaker in Persian |
| Whisper medium | 1.5 GB | 8 GB | Many languages |
| Whisper large-v3 | 3.1 GB | 16 GB | Slow without an NVIDIA card |

The command models are [Qwen3.5](https://huggingface.co/unsloth) run by [llama.cpp](https://github.com/ggml-org/llama.cpp); the speech models run in faster-whisper. With the Persian model, English speech uses Whisper `small`.

A graphics card (NVIDIA, a recent AMD or Intel card on Windows) or Apple Silicon makes commands much faster; on a processor alone, expect several seconds per command, or much longer on an old or low-memory computer. To force the graphics card on or off, use Settings or `LOCAL_GPU`. Intel-based Macs are not supported by the local models; use online mode there.

**Already downloaded a model?** On the Models page choose the folder or the files. MeMo accepts only the exact files of the models above (from the Hugging Face pages linked there), links or copies them in, and downloads whatever small files are still missing.

## Quick start

No other app is needed.

Download the project, then double-click `start.bat` (Windows) or run `sh start.sh` (Linux, macOS).

The first time, MeMo shows what it has to download (about 4 GB) and a button to start. Everything is kept in `~/.memo`. Settings are in the window.

## Building MeMo.exe (Windows)

Double-click `build.bat`. It installs what is missing (uv, Python 3.12, the libraries), runs the tests, builds `server\dist\MeMo.exe` and checks that it starts. Only Windows 10 or 11 and an internet connection are needed. The models are not inside the program; MeMo downloads them on first run.

## Online mode (optional)

To use Gemini instead of the local models, choose **Gemini** in Settings and enter one or more keys, separated by commas. When a key is rejected or rate limited, MeMo switches to the next one. Gemini rate limits apply per Google Cloud project, so keys from the same project share one limit.

## Using it

- Call the name first: «ممو، کروم رو باز کن», or "MeMo, open Chrome". After a command, you have 15 seconds to continue without the name; Stop ends that.
- If MeMo does not react to its name, add the spelling you see it use to the names in Settings, or pick another name. It can also act on every sentence (Settings → Wake word).
- On Windows, closing the window keeps MeMo listening in the tray, next to the clock. Quit from the tray icon's menu. On Linux and macOS, minimize the window instead.
- Every sentence near the microphone is transcribed to look for the name. With local models it stays on your computer; in online mode every sentence is sent to Gemini.
- A sentence is sent after a short pause.
- Simple commands (open a common app or site, volume, media keys, lock, the time) run without the AI model, so they are immediate.
- Risky actions ask first: say "yes" or "no" (بله / نه), or answer on screen.
- Nearby voices or a TV can be picked up as commands.
- To save memory, Settings → Free memory when idle unloads the command model after a while (the next such command waits for it to load again).
- Executed actions are logged in `~/.memo/audit.log`; memories are in `~/.memo/memory.json`.

## The window

Press **Ctrl+K** (or the Command button) on any page to type a command, with suggestions and your recent commands.

- **Home:** the microphone, quick buttons, and the conversation.
- **Models:** what suits this computer, downloading, and importing.
- **History:** every executed action, with search.
- **Memory:** what MeMo remembers; add or forget facts.
- **Access:** for each kind of action choose Normal (safe actions run at once), Ask or Off.
- **Settings:** theme, accent color, text size, animations; wake word, name, microphone, sensitivity; approval time, tray and start with Windows; AI mode, language and graphics card.

## Operating system notes

- **Linux:** the microphone needs PortAudio (`sudo apt install libportaudio2`); volume needs `pactl`; typing, shortcuts, and media keys need `xdotool` and an X11 session (not Wayland).
- **macOS:** allow the terminal under Accessibility (keyboard) and Screen Recording (screen).

## Troubleshooting

- **MeMo does not hear you:** choose the right default microphone in the system's sound settings and allow apps to use it (Windows: Privacy & security → Microphone).
- **A download fails:** everything comes from github.com and huggingface.co the first time; try with a VPN, then start MeMo again.
- **The command model does not start:** see `~/.memo/engine.log`. Usually there is too little free memory (pick a smaller model on the Models page). On Windows, a missing DLL means you need the [Visual C++ Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe).
- **HTTP 429 (online mode):** every key reached its rate limit. Wait, add a key from another project, or check your plan in AI Studio.
- **Model not found (HTTP 404, online mode):** set `LLM_MODEL` in `.env` to a model listed in AI Studio.
- **Online replies are slow or too simple:** `LLM_THINKING` in `.env` (`minimal`, `low`, `medium`, `high`) trades speed for reasoning.
