<p align="center"><img src="docs/banner.svg" alt="MeMo, a personal assistant that runs on your computer" width="880"></p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.3.1-7c6cff?style=for-the-badge" alt="Version 1.3.1">
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078d4?style=for-the-badge" alt="Windows 10 and 11">
  <img src="https://img.shields.io/badge/Ubuntu-22.04%2B-e95420?style=for-the-badge&logo=ubuntu&logoColor=white" alt="Ubuntu 22.04 and newer">
  <img src="https://img.shields.io/badge/Python-3.12%2B-3776ab?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12 and newer">
  <img src="https://img.shields.io/badge/AI-runs%20locally-22d3ee?style=for-the-badge" alt="The AI runs locally">
</p>

<p align="center">
  <b>Call its name, say what you want, and it does the job.</b><br>
  Persian, English and other languages · mouse and keyboard when needed · no account, no usage limits
</p>

<p align="center">
  <a href="#-quick-start"><b>Quick start</b></a> ·
  <a href="#-screenshots"><b>Screenshots</b></a> ·
  <a href="#-how-it-works"><b>How it works</b></a> ·
  <a href="#-using-memo"><b>Using MeMo</b></a> ·
  <a href="#-toolbox"><b>Toolbox</b></a> ·
  <a href="#-models"><b>Models</b></a> ·
  <a href="#-safety-and-privacy"><b>Safety</b></a> ·
  <a href="#-build"><b>Build</b></a>
</p>

<div dir="rtl">

> **ممو (MeMo)** دستیار هوش مصنوعی شخصی برای کامپیوتر شماست. اسمش را صدا بزنید و به فارسی بگویید چه می‌خواهید؛ برنامه باز می‌کند، فایل پیدا می‌کند، یادآور می‌گذارد و اگر لازم باشد خودش با ماوس و کیبورد کار را انجام می‌دهد. مدل‌ها روی خود کامپیوتر اجرا می‌شوند و زبان پنجره را می‌توانید از **Settings** فارسی کنید.

</div>

<p align="center"><img src="docs/demo.gif" alt="A spoken command, the command panel, models, access and settings" width="810"></p>
<p align="center"><sub>The window in action, with sample data.</sub></p>

## ✨ Highlights

<table>
<tr>
<td width="33%" valign="top">

### 🎙️ Voice first
Wake word, follow-up commands without the name, and a live conversation you can interrupt.

</td>
<td width="33%" valign="top">

### 🔒 Local by default
Speech and command models run on your computer. Online mode (Gemini) is your choice.

</td>
<td width="33%" valign="top">

### 🖱️ Screen control
Looks at the screen, clicks, types and drags until the job is done.

</td>
</tr>
<tr>
<td width="33%" valign="top">

### 🪶 Light and fast

Only what a voice assistant for your computer needs: the parts of a model are loaded when
they are first used, and the Toolbox holds just the app launcher, themes, languages and the
small desktop windows.

### 🛡️ You stay in charge
22 permission groups, approval for risky actions, an action log and undo for file changes.

</td>
<td width="33%" valign="top">

### 🌍 English and Persian
A right-to-left window in Persian, with dark and light themes and accent colors.

</td>
</tr>
</table>

## 🚀 Quick start

**Windows 10 or 11, without installing anything:** download `MeMo-1.3.1-windows-x64.zip` from the
[latest release](https://github.com/iMaBoLi/MeMo/releases/latest), unpack it and run `MeMo.exe`.
It was built and checked under Wine, not yet on a real Windows.

**From the source:**

You need Windows 10/11 or Ubuntu 22.04+, 4 GB of memory or more, and about 2 GB of free disk space
for the smallest models. Full steps: [installation](docs/INSTALL.md). With
[uv](https://docs.astral.sh/uv/) and Git installed:

```bash
git clone https://github.com/iMaBoLi/MeMo.git
cd MeMo
uv sync
uv run memo
```

1. The first screen recommends two models for your hardware: one understands speech, one carries out commands. Pick them and let them download.
2. Turn the microphone on and say **«ممو، کروم رو باز کن»** or **"MeMo, open Chrome"**.
3. Or press **Ctrl+K** and type.

> [!NOTE]
> On Linux the desktop needs `xdotool` and `xclip`, and screen control needs an X11 session (not Wayland). `./build-linux.sh` installs the other system packages. From the source, settings and data are kept in `portable/` (or the folder in `MEMO_DATA_DIR`).

## 📸 Screenshots

<table>
<tr>
<td width="50%"><img src="docs/screenshots/home.png" alt="The Home page"><p align="center"><b>Home</b>: status, voice, conversation and shortcuts</p></td>
<td width="50%"><img src="docs/screenshots/home-fa.png" alt="The Home page in Persian"><p align="center"><b>فارسی</b>: the same page, right to left</p></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/models.png" alt="The Models page"><p align="center"><b>Models</b>: what suits this computer</p></td>
<td width="50%"><img src="docs/screenshots/toolbox.png" alt="The Toolbox page"><p align="center"><b>Toolbox</b>: apps, themes, languages and desktop windows</p></td>
</tr>
</table>

## ⚙️ How it works

<p align="center"><img src="docs/how.svg" alt="A request goes through the speech model, the command model and a safety check" width="880"></p>

```mermaid
flowchart LR
    V([🎙️ Voice]) --> S[Speech model]
    T([⌨️ Typed]) --> Q{Simple command?}
    S --> Q
    Q -- yes --> P{Permission and risk check}
    Q -- no --> M[Command model] --> P
    P -- safe --> A[✅ Action]
    P -- risky --> C[✋ Your approval] --> A
    A --> R([💬 Reply])
```

Typed commands skip the speech model. Simple commands (open a common app or site, volume, media keys, lock, the time) skip the command model too, so they are immediate.

## 💬 Using MeMo

<p align="center"><img src="docs/use.svg" alt="Saying a command or typing it" width="880"></p>

- Say the name first («ممو», «میمو» or "MeMo"; you can change it in **Settings**). For a short while after a command the name is not needed.
- On Windows, closing the window keeps MeMo listening next to the clock.

| Page | What it is for |
|---|---|
| **Home** | Talk or type, see replies and recent activity |
| **Models** | Download, switch and delete models |
| **History** | Actions, commands, and undo for file changes |
| **Tasks** | To-do list and scheduled commands |
| **Toolbox** | Apps, themes, languages and desktop windows |
| **Memory** | What MeMo remembers about you |
| **Access** | What MeMo may do: without asking, normal, always ask, or off |
| **Settings** | Appearance, voice, general, AI and files |

### Handy commands

<p align="center"><img src="docs/commands.svg" alt="Timers, notes and screenshots" width="880"></p>

| Say or type | What happens |
|---|---|
| «کروم رو باز کن» · "open calculator" | Opens the program |
| «صدا رو بذار روی ۵۰» · "mute" · "next song" | Sound and media |
| «تایمر ۱۰ دقیقه» · «۲۰ دقیقه دیگه یادم بنداز آب بخورم» | A reminder with a sound; it survives a restart |
| «یادداشت کن فردا نان بخر» · "read my notes" | Notes, saved in `data/notes.txt` |
| «اسکرین شات بگیر» | Saved in `data/screenshots` |
| «روی صفحه چی می‌بینی» | Explains what is on the screen |
| «حالت کار» | Your own command |

The command panel (**Ctrl+K**, or type `/`) lists ready commands by group, completes with **Tab**, shows whether a command is instant or goes to the AI, pins favorites (**Ctrl+D**) and takes several commands at once with **Shift+Enter**.

Your own commands, in `config/commands.json`, open apps and web pages with one sentence:

```json
[{"say": ["حالت کار", "work mode"], "open": ["https://mail.google.com", "notepad"]}]
```

### Tasks, search and undo

- **Tasks** keeps priorities and due dates and reminds you while MeMo is open: "add a task", "what is on my list".
- **Scheduled commands** run every day at a time or every few minutes, only while MeMo is open, with the same permissions and approvals as typed ones.
- Files can be found by name, type, age and folder, and by the words inside text and Word (`.docx`) files.
- **History → File changes** takes back a file MeMo created, replaced or moved to the trash, unless you have changed it since. The last 30 changes are kept; files over 10 MB are not copied.

## 🖱️ Screen control

<p align="center"><img src="docs/screen.svg" alt="MeMo looks at the screen, moves the mouse, clicks and looks again" width="880"></p>

For jobs inside a program or web page, MeMo takes a picture of the screen, clicks, scrolls, drags or types, then looks again. Its window gets out of the way meanwhile. With several monitors, pick one in **Settings**.

- **Autopilot** (on by default) lets the mouse and keyboard work without asking at each step. Turned off, clicks and typing ask first.
- It is only as good as the command model: small models miss buttons, so use a larger one for long jobs. A custom model without vision cannot see the screen.

> [!TIP]
> **To stop it**, push the mouse into the top left corner of the screen. MeMo stops before its next mouse action.

## 🧰 Toolbox

| Page | What it does |
|---|---|
| **App launcher** | Find and start your programs |
| **Themes and accessibility** | Styles, effects, contrast, size and keyboard shortcuts |
| **Languages** | The language of the window and your own translations |
| **Desktop companions** | The status box, the orb and small widgets that stay on the desktop |

## 🤖 Models

The first screen recommends a pair for your hardware. On **Models** you can switch, download without switching, or delete at any time.

<p align="center"><img src="docs/computers.svg" alt="Bigger computers run bigger models" width="880"></p>

| Computer | Command model | Speech model (Persian / English) |
|---|---|---|
| Under 6 GB memory | Holo 3.1 0.8B | small / small |
| 6 GB or more | Holo 3.1 4B | Turbo Persian / small |
| 8 GB or more, and 8 cores or a 4 GB graphics card | Holo 3.1 4B | Turbo Persian / medium (8 cores), else small |
| 16 GB or more, and an 8 GB graphics card | Holo 3.1 9B | Turbo Persian / medium (8 cores), else small |

Low free disk space also lowers the recommendation. A graphics card (NVIDIA, AMD or Intel) speeds up the command model; speech recognition runs on the processor.

<details>
<summary><b>All 4 command models</b> (made for operating a computer, all can look at the screen)</summary>
<br>

**Download links:** MeMo downloads models by itself. To fetch one by hand, a command model needs both `model` and `vision`; a speech model needs every file listed under `all files`, in one folder. Then add it on **Models** with **Choose a folder**.

**Memory** is the computer's RAM. A graphics card is optional; **Graphics memory** is roughly what holds the whole model, for full speed.

| Model | Size | Memory | Graphics memory | Good for | Download links |
|---|---|---|---|---|---|
| Holo 3.1 0.8B | 790 MB | 4 GB | 4 GB | Made for operating a computer; tiny and fastest | [model](https://huggingface.co/mradermacher/Holo-3.1-0.8B-GGUF/resolve/a78bdf3064781ab564fcc7e189bd49765809820b/Holo-3.1-0.8B.Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/mradermacher/Holo-3.1-0.8B-GGUF/resolve/a78bdf3064781ab564fcc7e189bd49765809820b/Holo-3.1-0.8B.mmproj-Q8_0.gguf?download=true) |
| Holo 3.1 4B | 3.2 GB | 8 GB | 6 GB | Made for operating a computer; fast and accurate | [model](https://huggingface.co/mradermacher/Holo-3.1-4B-GGUF/resolve/72283b3ae666b79a6408dfa69d8b38643dac7fa8/Holo-3.1-4B.Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/mradermacher/Holo-3.1-4B-GGUF/resolve/72283b3ae666b79a6408dfa69d8b38643dac7fa8/Holo-3.1-4B.mmproj-Q8_0.gguf?download=true) |
| Holo 3.1 9B | 5.8 GB | 16 GB | 8 GB | Made for operating a computer; most accurate on a graphics card | [model](https://huggingface.co/mradermacher/Holo-3.1-9B-GGUF/resolve/ce69b76eaf72ddb71d270ee708d1c094b3dac346/Holo-3.1-9B.Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/mradermacher/Holo-3.1-9B-GGUF/resolve/ce69b76eaf72ddb71d270ee708d1c094b3dac346/Holo-3.1-9B.mmproj-Q8_0.gguf?download=true) |
| Holo 3.1 35B | 20.3 GB | 32 GB | 32 GB | Made for operating a computer; for powerful computers | [model](https://huggingface.co/mradermacher/Holo-3.1-35B-A3B-GGUF/resolve/987c5cc1ebc6c68b5240e19ee7d4d44cd2c3592c/Holo-3.1-35B-A3B.Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/mradermacher/Holo-3.1-35B-A3B-GGUF/resolve/987c5cc1ebc6c68b5240e19ee7d4d44cd2c3592c/Holo-3.1-35B-A3B.mmproj-Q8_0.gguf?download=true) |

</details>

<p align="center"><img src="docs/speech.svg" alt="A voice wave turning into text" width="880"></p>

<details>
<summary><b>All 26 speech models</b> (they run on the processor)</summary>
<br>

| Model | Size | Memory | Languages | Good for | Download links |
|---|---|---|---|---|---|
| Whisper large-v3-turbo Persian | 820 MB | 6 GB | Persian | Tuned for Persian | [model](https://huggingface.co/MohammadBeigi/faster-whisper-large-v3-turbo-persian-int8/resolve/a965a9c36c1d65eedc5d51e14dac7bc14042e02e/model.bin?download=true) · [all files](https://huggingface.co/MohammadBeigi/faster-whisper-large-v3-turbo-persian-int8/tree/a965a9c36c1d65eedc5d51e14dac7bc14042e02e) |
| Whisper tiny | 80 MB | 4 GB | Many | Tiny and instant; makes many mistakes | [model](https://huggingface.co/Systran/faster-whisper-tiny/resolve/d90ca5fe260221311c53c58e660288d3deb8d356/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-tiny/tree/d90ca5fe260221311c53c58e660288d3deb8d356) |
| Whisper base | 150 MB | 4 GB | Many | Very light; fair in English | [model](https://huggingface.co/Systran/faster-whisper-base/resolve/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-base/tree/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66) |
| Whisper small | 490 MB | 4 GB | Many | Light and fast; weaker in Persian | [model](https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120) |
| Whisper medium | 1.5 GB | 8 GB | Many | General model, many languages | [model](https://huggingface.co/Systran/faster-whisper-medium/resolve/08e178d48790749d25932bbc082711ddcfdfbc4f/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-medium/tree/08e178d48790749d25932bbc082711ddcfdfbc4f) |
| Whisper large-v3 | 3.1 GB | 16 GB | Many | Large general model; slow without an NVIDIA card | [model](https://huggingface.co/Systran/faster-whisper-large-v3/resolve/edaa852ec7e145841d8ffdb056a99866b5f0a478/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-large-v3/tree/edaa852ec7e145841d8ffdb056a99866b5f0a478) |
| Whisper large-v3-turbo | 1.6 GB | 8 GB | Many | Accurate in many languages and fairly fast | [model](https://huggingface.co/deepdml/faster-whisper-large-v3-turbo-ct2/resolve/4df90f75321148c3a29a9e2351b7ddf8f5b115a8/model.bin?download=true) · [all files](https://huggingface.co/deepdml/faster-whisper-large-v3-turbo-ct2/tree/4df90f75321148c3a29a9e2351b7ddf8f5b115a8) |
| Distil-Whisper large-v3 | 1.5 GB | 8 GB | English | English only; near large-v3 accuracy, much faster | [model](https://huggingface.co/Systran/faster-distil-whisper-large-v3/resolve/c3058b475261292e64a0412df1d2681c06260fab/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-distil-whisper-large-v3/tree/c3058b475261292e64a0412df1d2681c06260fab) |
| Whisper tiny English | 80 MB | 4 GB | English | Tiny, English only | [model](https://huggingface.co/Systran/faster-whisper-tiny.en/resolve/0d3d19a32d3338f10357c0889762bd8d64bbdeba/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-tiny.en/tree/0d3d19a32d3338f10357c0889762bd8d64bbdeba) |
| Whisper base English | 150 MB | 4 GB | English | Very light, English only | [model](https://huggingface.co/Systran/faster-whisper-base.en/resolve/3d3d5dee26484f91867d81cb899cfcf72b96be6c/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-base.en/tree/3d3d5dee26484f91867d81cb899cfcf72b96be6c) |
| Whisper small English | 490 MB | 4 GB | English | Light and good in English | [model](https://huggingface.co/Systran/faster-whisper-small.en/resolve/d1d751a5f8271d482d14ca55d9e2deeebbae577f/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-small.en/tree/d1d751a5f8271d482d14ca55d9e2deeebbae577f) |
| Whisper medium English | 1.5 GB | 8 GB | English | Accurate English | [model](https://huggingface.co/Systran/faster-whisper-medium.en/resolve/a29b04bd15381511a9af671baec01072039215e3/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-medium.en/tree/a29b04bd15381511a9af671baec01072039215e3) |
| Whisper large-v2 | 3.1 GB | 16 GB | Many | Large general model; steady on quiet audio | [model](https://huggingface.co/Systran/faster-whisper-large-v2/resolve/f0fe81560cb8b68660e564f55dd99207059c092e/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-whisper-large-v2/tree/f0fe81560cb8b68660e564f55dd99207059c092e) |
| Distil-Whisper small English | 340 MB | 4 GB | English | Very fast English | [model](https://huggingface.co/Systran/faster-distil-whisper-small.en/resolve/ef77d90526ccd62cde3808ee70626a01e5cf83e4/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-distil-whisper-small.en/tree/ef77d90526ccd62cde3808ee70626a01e5cf83e4) |
| Distil-Whisper medium English | 790 MB | 8 GB | English | Fast, accurate English | [model](https://huggingface.co/Systran/faster-distil-whisper-medium.en/resolve/80ddfce281f77766d8943d63109199fc8145dfa5/model.bin?download=true) · [all files](https://huggingface.co/Systran/faster-distil-whisper-medium.en/tree/80ddfce281f77766d8943d63109199fc8145dfa5) |
| Distil-Whisper large-v3.5 | 1.5 GB | 8 GB | English | The newest fast English model | [model](https://huggingface.co/Purfview/faster-distil-whisper-large-v3.5/resolve/d5d2dfb3217791c127b3d86be9ecfc5795c6e307/model.bin?download=true) · [all files](https://huggingface.co/Purfview/faster-distil-whisper-large-v3.5/tree/d5d2dfb3217791c127b3d86be9ecfc5795c6e307) |
| Whisper large-v3-turbo Turkish | 1.6 GB | 8 GB | Turkish | Tuned for Turkish | [model](https://huggingface.co/vincespeed/faster-whisper-large-v3-turbo-turkish/resolve/9155d21dbb68f11ca836fb255af870f3f582723b/model.bin?download=true) · [all files](https://huggingface.co/vincespeed/faster-whisper-large-v3-turbo-turkish/tree/9155d21dbb68f11ca836fb255af870f3f582723b) |
| Kotoba Whisper v2 Japanese | 1.5 GB | 8 GB | Japanese | Tuned for Japanese | [model](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0-faster/resolve/f44edd35eaeb2274e85ac7b31fb2c6f59ff1c4bc/model.bin?download=true) · [all files](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0-faster/tree/f44edd35eaeb2274e85ac7b31fb2c6f59ff1c4bc) |
| Whisper small Egyptian Arabic | 490 MB | 4 GB | Arabic | Tuned for Egyptian Arabic | [model](https://huggingface.co/moeshawky/faster-whisper-small-egyptian-arabic/resolve/2e9e3b121068c1c6326aabb762b2e89092f62bbc/model.bin?download=true) · [all files](https://huggingface.co/moeshawky/faster-whisper-small-egyptian-arabic/tree/2e9e3b121068c1c6326aabb762b2e89092f62bbc) |
| Whisper large-v3-turbo int8 | 820 MB | 6 GB | Many | Accurate in many languages; half the size of turbo | [model](https://huggingface.co/Zoont/faster-whisper-large-v3-turbo-int8-ct2/resolve/846f74797293e5f605d509a6ab5395a1f2f2874e/model.bin?download=true) · [all files](https://huggingface.co/Zoont/faster-whisper-large-v3-turbo-int8-ct2/tree/846f74797293e5f605d509a6ab5395a1f2f2874e) |
| Whisper large-v3 Russian | 1.4 GB | 8 GB | Russian | Tuned for Russian | [model](https://huggingface.co/bzikst/faster-whisper-large-v3-russian-int8/resolve/157ceddec5214ab3f5f710ae8e377058807d2e97/model.bin?download=true) · [all files](https://huggingface.co/bzikst/faster-whisper-large-v3-russian-int8/tree/157ceddec5214ab3f5f710ae8e377058807d2e97) |
| Belle Whisper large-v3-turbo Chinese | 820 MB | 6 GB | Chinese | Tuned for Chinese | [model](https://huggingface.co/wolfofbackstreet/faster-whisper-belle-whisper-large-v3-turbo-zh-ct2-int8/resolve/ef9ab19499832591c015da632b9848c7edfaea64/model.bin?download=true) · [all files](https://huggingface.co/wolfofbackstreet/faster-whisper-belle-whisper-large-v3-turbo-zh-ct2-int8/tree/ef9ab19499832591c015da632b9848c7edfaea64) |
| Whisper large-v3-turbo Korean | 3.0 GB | 8 GB | Korean | Tuned for Korean | [model](https://huggingface.co/ghost613/faster-whisper-large-v3-turbo-korean/resolve/24ac9326be16e128adb4c855f5a91cf457deb856/model.bin?download=true) · [all files](https://huggingface.co/ghost613/faster-whisper-large-v3-turbo-korean/tree/24ac9326be16e128adb4c855f5a91cf457deb856) |
| Distil-Whisper large-v3 French | 2.1 GB | 8 GB | French | Fast model tuned for French | [model](https://huggingface.co/brandenkmurray/faster-whisper-large-v3-french-distil-dec16/resolve/057779b44e85919e09a2e810f323a505cf7da195/model.bin?download=true) · [all files](https://huggingface.co/brandenkmurray/faster-whisper-large-v3-french-distil-dec16/tree/057779b44e85919e09a2e810f323a505cf7da195) |
| Whisper small Hindi | 490 MB | 4 GB | Hindi | Light, tuned for Hindi | [model](https://huggingface.co/collabora/faster-whisper-small-hindi/resolve/92e09a8982af971cf2033ed592d4ef8b249baad2/model.bin?download=true) · [all files](https://huggingface.co/collabora/faster-whisper-small-hindi/tree/92e09a8982af971cf2033ed592d4ef8b249baad2) |
| Whisper large-v3 Urdu | 2.9 GB | 16 GB | Urdu | Tuned for Urdu; large | [model](https://huggingface.co/echovastudio/faster-whisper-large-v3-urdu/resolve/809ec44767cc7ff5ee615d754e9a91d8bebbf68f/model.bin?download=true) · [all files](https://huggingface.co/echovastudio/faster-whisper-large-v3-urdu/tree/809ec44767cc7ff5ee615d754e9a91d8bebbf68f) |

</details>

### Your own models

<p align="center"><img src="docs/own.svg" alt="Model files dropping into the models folder" width="880"></p>

- On **Models**, add any GGUF model with tool calling, or any faster-whisper model, by its Hugging Face `owner/name`.
- Already downloaded a model from the lists above? Use **Choose a folder** or **Choose files**.
- Any other GGUF command model works too: add it the same way, with its `mmproj` file beside it so it can look at the screen. It needs to support tool calling.

### Online mode (optional)

<p align="center"><img src="docs/online.svg" alt="Requests going to Gemini and back" width="880"></p>

Choose **Gemini** in Settings and enter one or more API keys, separated by commas. What you ask, and pictures of the screen when MeMo looks at it, are then sent to Google.

## 🌍 Languages

<p align="center"><img src="docs/languages.svg" alt="Greetings in several languages" width="880"></p>

The window is in English or Persian (**Settings**, window language), and **Localization studio** lets you correct words or add a language. What you say can be in any language of a speech model you downloaded.

## 🛡️ Safety and privacy

<p align="center"><img src="docs/safety.svg" alt="A risky action waiting for approval" width="880"></p>

- Risky actions ask first. For critical ones (shut down, delete or overwrite files, run programs) a simple «بله» is not enough: click Approve or say «تأیید».
- With **Autopilot** on, ordinary clicks and typing do not ask. These still do: typing into a terminal, the Run window or a window MeMo cannot identify; keys such as Delete or Win+R; and clicks on things like delete, buy, pay, send, install or password.
- File tools stay inside your home folder and never touch MeMo itself.

> [!WARNING]
> MeMo judges a click by the model's own description of it and cannot verify what is under the pointer. Text on the screen or a web page could try to steer the model. Watch it, or turn Autopilot off, where a wrong click would cost you. Do not run MeMo as administrator.

<details>
<summary><b>The 22 permission groups on the Access page</b></summary>
<br>

| Group | Allows |
|---|---|
| Open applications | Start programs on this computer |
| Open web pages | Open sites and searches in the browser |
| System information | Read the system name and the time |
| Sound and media | Volume, play, pause, skip |
| Lock the screen | Lock this computer |
| Power | Shut down, restart, sleep, sign out |
| Screen brightness | Make the screen brighter or darker |
| Program windows | Switch to, resize and close open windows |
| Open files and folders | Open them with their own program |
| Find files | See file and folder names |
| Read files | Open the contents of text files |
| Change files | Create, replace, move, rename, trash |
| Mouse and screen control | Watch the screen and operate it |
| Keyboard | Type text and press shortcuts |
| See the screen | Take a screenshot, to read or to keep |
| Reminders | Timers and reminders |
| Notes | Write and read quick notes |
| Tasks | Read and change the to-do list |
| Clipboard | Read and write copied text |
| Installed programs | Find and start any installed program |
| Run programs | Any command, with arguments |
| Memory | Remember and forget facts |

</details>

| Listener | Reachable from | Protection |
|---|---|---|
| Local model | this computer | a random key for each start |
| Local API (off by default) | this computer | token, rate limit, web pages refused |

In local mode nothing leaves the computer except what you ask for: model downloads and the pages you open. Details: [security and privacy](docs/SECURITY.md).

## ⚙️ Settings

Appearance, voice, approvals and the AI are set on the **Settings** page and kept in
`config/settings.json`. Every key, environment variable and permission is listed in
[configuration](docs/CONFIGURATION.md).

## 📦 Build

<p align="center"><img src="docs/build.svg" alt="The build screen ticking off its steps" width="880"></p>

**Windows 10 or 11**, in a terminal in the project folder:

```bat
powershell -ExecutionPolicy Bypass -File build.ps1 -Terminal
```

For a window with a **Build MeMo** button, use `-STA -File build.ps1` in place of `-File build.ps1 -Terminal`.

**Ubuntu 22.04 or newer:**

```bash
./build-linux.sh
```

Both install what is missing, run the tests and build into `dist/MeMo`, showing a progress screen (details go to a log file). Run `MeMo.exe` in that folder, on Windows and Linux alike; each build runs only on the system that made it. The built app needs no other program. After building in a plain root shell, give the folder to your user with `chown -R USER dist/MeMo`; MeMo does not run as root.

| Folder in `dist/MeMo` | Contents |
|---|---|
| `config` | `settings.json` and your commands |
| `data` | memory and other things you saved |
| `models` | the AI models (downloaded on first run) |
| `engine` | the program that runs them |
| `logs` | actions and errors |

`config/settings.json` is written with all options on the first run and can be edited by hand. In **Settings** you can save a copy (without API keys) and load it on this or another computer.

## 🩺 Troubleshooting

| Problem | What to do |
|---|---|
| "The model could not start" | Too little memory: choose a smaller model on **Models**; see `logs/engine.log` |
| A download fails | Check the connection and free disk space, then try again; it continues where it stopped |
| It does not hear you | Choose the microphone and sensitivity in **Settings** |
| A tool says it is switched off | Check **Access** |
| The phone cannot connect | Same network, allow port 8738 in the firewall, accept the certificate |
| Anything else | **Diagnostics and recovery → Report**: versions, health and the end of the log, without keys |

## 🧑‍💻 Developing

```text
memo/
├── ai/        model catalogue, downloads, llama.cpp engine, chat client
├── core/      agent loop, audit, undo, schedules
├── tools/     tools the model can call
├── features/  Toolbox pages
├── voice/     microphone, speech recognition, wake word
├── system/    operating system integration
├── settings/  settings, preferences, permissions, data migration
└── ui/        the window (HTML, CSS, JavaScript) and translations
```

```bash
uv run python scripts/preview.py --ready   # the window in a browser, http://127.0.0.1:8765, no models
uv run ruff check .
uv run pytest
```

## 📚 More

| | |
|---|---|
| 📖 [User guide](docs/USER_GUIDE.md) | 💾 [Installation](docs/INSTALL.md) |
| ⚙️ [Configuration](docs/CONFIGURATION.md) | 🔌 [API and tools](docs/API.md) |
| 🏗️ [Architecture](docs/ARCHITECTURE.md) | |
| 🧑‍💻 [Developing](docs/DEVELOPING.md) | 🤝 [Contributing](CONTRIBUTING.md) |
| 🛡️ [Security and privacy](docs/SECURITY.md) | 📊 [State of the features](docs/STATUS.md) |
| 📝 [Changelog](CHANGELOG.md) | ⚖️ [Third-party licences](docs/LICENSES.md) |

> [!IMPORTANT]
> "Implemented" does not yet mean proven in real use: the automated tests run on Linux, and on Windows only through Wine; nothing was tried on a real Windows or with a real microphone. See [state of the features](docs/STATUS.md).

The window uses [Vazirmatn](https://github.com/rastikerdar/vazirmatn) and [Google Sans](https://github.com/googlefonts/googlesans), both under the SIL Open Font License (copies in `memo/ui/fonts`).

<p align="center"><sub>Made by <a href="https://github.com/iMaBoLi">iMaBoLi</a></sub></p>
