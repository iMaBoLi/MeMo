# MeMo 1.4.1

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

MeMo recommends and downloads them on first start. You can also add a GGUF command model with
tool calling (with its `mmproj` file to see the screen) or a faster-whisper speech model.
Whisper in GGUF format does not work.

<details>
<summary><b>All 4 command models</b> (made for operating a computer, all can look at the screen)</summary>
<br>

**Download links:** MeMo downloads models by itself. To fetch one by hand, a command model needs both `model` and `vision`; a speech model needs every file listed under `all files`, in one folder. Then add it on **Models** with **Choose a folder**.

**Memory** is the computer's RAM. A graphics card is optional; **Graphics memory** is roughly what holds the whole model, for full speed.

| --- | --- | --- | --- | --- |

</details>

<details>
<summary><b>All 16 speech models</b> (they run on the processor)</summary>
<br>

| Model | Size | Memory | Good for | Download links |
| --- | --- | --- | --- | --- |
| Whisper tiny | 80 MB | 4 GB | Tiny and instant; makes many mistakes | [model](https://huggingface.co/Systran/faster-whisper-tiny/resolve/d90ca5fe260221311c53c58e660288d3deb8d356/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-tiny/tree/d90ca5fe260221311c53c58e660288d3deb8d356) |
| Whisper base | 150 MB | 4 GB | Very light; fair accuracy | [model](https://huggingface.co/Systran/faster-whisper-base/resolve/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-base/tree/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66) |
| Whisper small | 490 MB | 4 GB | Light and fast | [model](https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120) |
| Whisper medium | 1.5 GB | 8 GB | General model | [model](https://huggingface.co/Systran/faster-whisper-medium/resolve/08e178d48790749d25932bbc082711ddcfdfbc4f/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-medium/tree/08e178d48790749d25932bbc082711ddcfdfbc4f) |
| Whisper large-v3 | 3.1 GB | 16 GB | Large general model; slow without an NVIDIA card | [model](https://huggingface.co/Systran/faster-whisper-large-v3/resolve/edaa852ec7e145841d8ffdb056a99866b5f0a478/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-large-v3/tree/edaa852ec7e145841d8ffdb056a99866b5f0a478) |
| Whisper large-v3-turbo | 1.6 GB | 8 GB | Accurate and fairly fast | [model](https://huggingface.co/deepdml/faster-whisper-large-v3-turbo-ct2/resolve/4df90f75321148c3a29a9e2351b7ddf8f5b115a8/model.bin?download=true) · [all files](https://huggingface.co/deepdml/faster-whisper-large-v3-turbo-ct2/tree/4df90f75321148c3a29a9e2351b7ddf8f5b115a8) |
| Distil-Whisper large-v3 | 1.5 GB | 8 GB | Near large-v3 accuracy, much faster | [model](https://huggingface.co/Systran/faster-distil-whisper-large-v3/resolve/c3058b475261292e64a0412df1d2681c06260fab/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-distil-whisper-large-v3/tree/c3058b475261292e64a0412df1d2681c06260fab) |
| Whisper tiny English | 80 MB | 4 GB | Tiny and quick | [model](https://huggingface.co/Systran/faster-whisper-tiny.en/resolve/0d3d19a32d3338f10357c0889762bd8d64bbdeba/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-tiny.en/tree/0d3d19a32d3338f10357c0889762bd8d64bbdeba) |
| Whisper base English | 150 MB | 4 GB | Very light | [model](https://huggingface.co/Systran/faster-whisper-base.en/resolve/3d3d5dee26484f91867d81cb899cfcf72b96be6c/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-base.en/tree/3d3d5dee26484f91867d81cb899cfcf72b96be6c) |
| Whisper small English | 490 MB | 4 GB | Light and good | [model](https://huggingface.co/Systran/faster-whisper-small.en/resolve/d1d751a5f8271d482d14ca55d9e2deeebbae577f/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-small.en/tree/d1d751a5f8271d482d14ca55d9e2deeebbae577f) |
| Whisper medium English | 1.5 GB | 8 GB | Accurate | [model](https://huggingface.co/Systran/faster-whisper-medium.en/resolve/a29b04bd15381511a9af671baec01072039215e3/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-medium.en/tree/a29b04bd15381511a9af671baec01072039215e3) |
| Whisper large-v2 | 3.1 GB | 16 GB | Large general model; steady on quiet audio | [model](https://huggingface.co/Systran/faster-whisper-large-v2/resolve/f0fe81560cb8b68660e564f55dd99207059c092e/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-large-v2/tree/f0fe81560cb8b68660e564f55dd99207059c092e) |
| Distil-Whisper small English | 340 MB | 4 GB | Very fast | [model](https://huggingface.co/Systran/faster-distil-whisper-small.en/resolve/ef77d90526ccd62cde3808ee70626a01e5cf83e4/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-distil-whisper-small.en/tree/ef77d90526ccd62cde3808ee70626a01e5cf83e4) |
| Distil-Whisper medium English | 790 MB | 8 GB | Fast and accurate | [model](https://huggingface.co/Systran/faster-distil-whisper-medium.en/resolve/80ddfce281f77766d8943d63109199fc8145dfa5/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-distil-whisper-medium.en/tree/80ddfce281f77766d8943d63109199fc8145dfa5) |
| Distil-Whisper large-v3.5 | 1.5 GB | 8 GB | The newest fast model | [model](https://huggingface.co/Purfview/faster-distil-whisper-large-v3.5/resolve/d5d2dfb3217791c127b3d86be9ecfc5795c6e307/model.bin?download=true) · [all files](https://huggingface.co/Purfview/faster-distil-whisper-large-v3.5/tree/d5d2dfb3217791c127b3d86be9ecfc5795c6e307) |
| Whisper large-v3-turbo int8 | 820 MB | 6 GB | Accurate; half the size of turbo | [model](https://huggingface.co/Zoont/faster-whisper-large-v3-turbo-int8-ct2/resolve/846f74797293e5f605d509a6ab5395a1f2f2874e/model.bin?download=true) · [all files](https://huggingface.co/Zoont/faster-whisper-large-v3-turbo-int8-ct2/tree/846f74797293e5f605d509a6ab5395a1f2f2874e) |

</details>

## Licences

MeMo has no licence file yet. The fonts Google Sans and Vazirmatn (used for Persian text) are under the SIL Open
Font License (copies in `memo/ui/fonts`).
