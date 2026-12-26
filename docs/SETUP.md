# Setup

You need a computer (Windows, Linux, or macOS) with a microphone. Both AI models run on the computer: no API key, no usage limits, and your voice stays on it.

| Job | Model | Download | Notes |
|---|---|---|---|
| Speech to text (Persian) | [Whisper large-v3-turbo Persian, int8](https://huggingface.co/MohammadBeigi/faster-whisper-large-v3-turbo-persian-int8), run by faster-whisper | about 0.8 GB | Fine-tuned for Persian; its author reports 8.8% word error rate on a FLEURS sample |
| Running commands | [Qwen3.5 4B](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF), run by [llama.cpp](https://github.com/ggml-org/llama.cpp) | about 3.4 GB | Calls MeMo's tools and can read screenshots |

English speech uses Whisper `small`, downloaded the first time you use it.

**Recommended:** 8 GB of memory or more and about 8 GB of free disk. With less memory, set `LOCAL_MODEL=qwen3.5-2b` in `.env` (simpler, so it makes more mistakes). An NVIDIA GPU or Apple Silicon makes commands much faster; on a CPU alone, expect several seconds per command, or much longer on an old or low-memory computer. To use an AMD or Intel graphics card on Windows or Linux, set `LOCAL_GPU=on`. Intel-based Macs are not supported by the local model; use online mode there.

## Quick start

No other app is needed: MeMo downloads the AI engine and models into its own data folder (`~/.memo`).

1. Download the project (`git clone https://github.com/iMaBoLi/MeMo.git`, or **Code → Download ZIP** on GitHub).
2. Windows: double-click `start.bat`. Linux or macOS: `sh start.sh`.
3. The first run installs what it needs and downloads the two models (about 4 GB).
4. When it says it is listening, speak. You can also type a command.

## Online mode (optional)

To use Gemini instead of the local models, set `MEMO_AI=gemini` in `.env` and write one or more keys in `.env`, separated by commas: `LLM_API_KEY=key1,key2`. When a key is rejected or rate limited, MeMo switches to the next one. Gemini rate limits apply per Google Cloud project, so keys from the same project share one limit.

## Using it

- A sentence is sent after a short pause.
- Risky actions ask first: say "yes" or "no" (بله / نه), or answer on screen.
- Nearby voices or a TV can be picked up as commands.
- Executed actions are logged in `~/.memo/audit.log`; memories are in `~/.memo/memory.json`.

## Operating system notes

- **Linux:** the microphone needs PortAudio (`sudo apt install libportaudio2`); volume needs `pactl`; typing, shortcuts, and media keys need `xdotool` and an X11 session (not Wayland).
- **macOS:** allow the terminal under Accessibility (keyboard) and Screen Recording (screen).

## Troubleshooting

- **MeMo does not hear you:** choose the right default microphone in the system's sound settings and allow apps to use it (Windows: Privacy & security → Microphone).
- **A download fails:** everything comes from github.com and huggingface.co the first time; try with a VPN, then start MeMo again.
- **The command model does not start:** see `~/.memo/engine.log`. Usually there is too little free memory (use `qwen3.5-2b`). On Windows, a missing DLL means you need the [Visual C++ Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe).
- **HTTP 429 (online mode):** every key reached its rate limit. Wait, add a key from another project, or check your plan in AI Studio.
- **Model not found (HTTP 404, online mode):** set `LLM_MODEL` in `.env` to a model listed in AI Studio.
- **Online replies are slow or too simple:** `LLM_THINKING` in `.env` (`minimal`, `low`, `medium`, `high`) trades speed for reasoning.
