# MeMo 1.5.0

MeMo is a voice assistant for your computer. It speaks and understands English only. Call its name and say what you want: it opens
programs, finds files, sets reminders and, when needed, uses the mouse and keyboard. The models
run on your computer; online mode (Gemini) is optional, and then what you say and pictures of
the screen go to Google.

## Run from the source

Needs Windows 10/11 or Ubuntu 22.04+, 4 GB of memory, [Git](https://git-scm.com/) and
[uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/iMaBoLi/MeMo.git
cd MeMo
uv sync
uv run memo
```

On Ubuntu, `./build-linux.sh` installs the system packages. Screen control needs an X11 session.

## Build

Windows:

```bat
powershell -ExecutionPolicy Bypass -File build.ps1 -Terminal
```

For a window with a button: `powershell -ExecutionPolicy Bypass -STA -File build.ps1`.

Ubuntu: `./build-linux.sh`

The app is `dist/MeMo/MeMo.exe` (same name on Linux). Building again keeps `config`, `data`,
`models`, `engine` and `logs` next to it.

## Files

A built app keeps everything next to itself; from the source it is in `portable/`, or in
`MEMO_DATA_DIR`. Settings are in `config/settings.json`, your own commands in
`config/commands.json`:

```json
[{"say": ["work mode"], "open": ["https://mail.google.com", "notepad"]}]
```

## Models

The **Models** page lists speech-to-text models and command models on separate tabs. MeMo
recommends a pair for the computer and downloads it on first start.

- **Made for one language:** speech models tuned for Persian, Arabic, Turkish, Russian, Chinese,
  Japanese, Korean, French, Hindi or Urdu. The window and the replies stay English. With one of
  these, keep "Always answer" on, or add the name in that language under Settings → Voice.
- **Speech to text:** standard Whisper (tiny to large-v3 and turbo), English only, Distil-Whisper
  and compact int8 builds.
- **Command models:** Holo and EvoCUA (made for operating a computer), Qwen 3.5 and 3.6, Gemma 4,
  Ministral 3, gpt-oss, GLM 4.6V, and small specialized ones such as FunctionGemma, LFM 2.5,
  Phi-4 mini and Granite 4.0.

**Add any model** on either tab: paste a Hugging Face address or `owner/name` (for one file,
`owner/name:file.gguf`), or choose a folder or files you already have.

- A command model must be GGUF with tool calling. An `mmproj` file beside it lets it see the screen.
- A speech model must be in the faster-whisper (CTranslate2) format. When its name says a
  language (such as "persian"), it is used for that language.

**Memory** is the computer's RAM. A graphics card is optional.

## Licences

MeMo has no licence file yet. The fonts Google Sans and Vazirmatn (used for Persian text) are under the SIL Open
Font License (copies in `memo/ui/fonts`).
