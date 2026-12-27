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

### 🧰 61 toolbox pages
Documents, data, slides, media, code, Git, meetings, translation, automation and more.

</td>
<td width="33%" valign="top">

### 🛡️ You stay in charge
46 permission groups, approval for risky actions, an action log and undo for file changes.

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
<td width="50%"><img src="docs/screenshots/toolbox.png" alt="The Toolbox page"><p align="center"><b>Toolbox</b>: every other tool, by group</p></td>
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
| **Toolbox** | All the other tools |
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

61 pages in seven groups. Each has a short "How to use this". **Control centre** lists models, agents and tools, and switches single tools off. Some pages need outside software (an image engine, a connected service, `bubblewrap`) and work only where it is present.

<details>
<summary>⚡ <b>Productivity</b> · 13 pages</summary>
<br>

| Page | What it does |
|---|---|
| **Clipboard** | What you copied, ready to use again |
| **Text actions** | Summarize, translate, rewrite and explain text |
| **App launcher** | Find and start your programs |
| **Focus mode** | A timer for one task, without distractions |
| **Workspaces** | Save your open programs and window layout, and bring them back |
| **Work sessions** | Keep the goal, files and history of each piece of work |
| **Projects** | Tasks by project, with progress and late work |
| **Meeting assistant** | Record, transcribe, summarize and collect the tasks |
| **Translator** | Translate text as you copy it, and speech from recordings |
| **Notifications** | Sort and sum up what the system tells you |
| **Smart suggestions** | Shortcuts, tools and fixes that fit what you do; you decide |
| **Selection toolbar** | Quick actions beside the text you select |
| **Screen selection** | Mark a part of the screen and ask about it |

</details>

<details>
<summary>🧠 <b>Knowledge</b> · 8 pages</summary>
<br>

| Page | What it does |
|---|---|
| **Knowledge base** | Search and ask about your PDF, Word and text files |
| **Search everything** | Programs, documents, files, tasks, notes and history |
| **Ask the web** | An answer from the internet, with its sources |
| **Files by meaning** | Describe a file to find it, or summarize one |
| **Visual reports** | Charts of your activity, resources and your own data |
| **Knowledge graph** | How the people, projects and subjects in your notes and files connect |
| **Timeline** | What happened when: notes, projects, documents and commands |
| **Activity insights** | How you use MeMo, day by day, kept on this computer |

</details>

<details>
<summary>🤖 <b>Agent</b> · 4 pages</summary>
<br>

| Page | What it does |
|---|---|
| **Mission control** | Running and past tasks, step by step |
| **Phone companion** | Send commands and text from your phone, and watch the work |
| **App profiles and models** | Behaviour, model, permissions and shortcuts for each program |
| **Live voice conversation** | Talk back and forth, and cut in whenever you like |

</details>

<details>
<summary>🔁 <b>Automation</b> · 7 pages</summary>
<br>

| Page | What it does |
|---|---|
| **Workflows and my commands** | Chain commands, add conditions, and say them in your own words |
| **Automatic rules** | Run a command when something happens |
| **Template library** | Ready commands for code, data and writing |
| **Browser agent** | Open sites, read them, fill forms and press buttons |
| **Agents team** | Specialists that share one job |
| **Windows and elements** | See open windows and press their buttons by name |
| **Plugins** | Add abilities made by others, with their permissions in your hands |

</details>

<details>
<summary>🎨 <b>Studios</b> · 14 pages</summary>
<br>

| Page | What it does |
|---|---|
| **Document studio** | Make, convert and compare Word, PDF and Markdown files |
| **Presentation studio** | Slides from text, a file or a subject, as PowerPoint and PDF |
| **Data analysis** | Question, check and chart CSV, Excel and JSON data |
| **Spreadsheet assistant** | Formulas, error checks, summaries and charts for Excel |
| **Media studio** | Transcripts, subtitles, cutting, joining and cleaning audio and video |
| **File conversion** | Convert images, documents, sound and video, one or a whole folder |
| **Coding studio** | Understand a project, change its code with a preview, test and undo |
| **Smart terminal** | Commands from your words, explained before they run |
| **Git and projects** | Status, differences, branches, commits and remotes of your repositories |
| **Code sandbox** | Run generated code apart from your files and the network |
| **API testing** | Send HTTP requests, save collections and run tests |
| **Database explorer** | Look into SQLite databases, search, chart and back them up |
| **Image studio** | Make pictures from words and edit them: background, size, objects, batches |
| **Design assistant** | Posters, banners, covers and social pictures, editable, with your templates |

</details>

<details>
<summary>🗂️ <b>Files</b> · 1 page</summary>
<br>

| Page | What it does |
|---|---|
| **Archive manager** | Duplicates, large and old files, sorting and ZIP files |

</details>

<details>
<summary>🛠️ <b>System</b> · 14 pages</summary>
<br>

| Page | What it does |
|---|---|
| **Developer mode** | Tool calls, timings, tokens and technical reports |
| **Performance** | Memory, processor and graphics use, and what MeMo does about pressure |
| **Diagnostics and recovery** | Check MeMo's parts, back up and restore |
| **Error diagnosis** | Explain errors and logs and suggest what to do |
| **Themes and accessibility** | Styles, effects, contrast, size and keyboard shortcuts |
| **Control centre** | Models, tools and agents in one place |
| **Backup centre** | Scheduled and encrypted backups, compared and restored piece by piece |
| **Software manager** | Installed programs, updates, install and remove, and what starts with the system |
| **Network intelligence** | Connection, speed, latency and help with network problems |
| **System cleanup** | Find temporary files and caches and free space safely |
| **Localization studio** | Translate the window, correct words and add languages |
| **Quality centre** | Tests, module health, dependencies, speed and accessibility |
| **Integration hub** | Connect services, keep their tokens safe and see everything that is sent |
| **Desktop companions** | A floating assistant, a live panel and widgets on your desktop |

</details>

### 📱 Phone companion

Off until you turn it on. It serves HTTPS on the local network (port `8738`); a phone pairs with a one-time code, gets its own revocable token, and can send commands and text and watch the work. It **cannot** approve a risky action.

### 🧩 Plugins

A plugin is a folder with `plugin.json` and `main.py`. It starts switched off, shows the permissions it wants, and every call asks for approval. See the [plugin guide](docs/plugins.md) and the [dice example](examples/plugins/dice).

## 🤖 Models

The first screen recommends a pair for your hardware. On **Models** you can switch, download without switching, or delete at any time.

<p align="center"><img src="docs/computers.svg" alt="Bigger computers run bigger models" width="880"></p>

| Computer | Command model | Speech model (Persian / English) |
|---|---|---|
| Under 6 GB memory | Qwen3.5 0.8B | small / small |
| 6 GB or more | Qwen3.5 2B | Turbo Persian / small |
| 8 GB or more, and 8 cores or a 4 GB graphics card | Qwen3.5 4B | Turbo Persian / medium (8 cores), else small |
| 16 GB or more, and an 8 GB graphics card | Qwen3.5 9B | Turbo Persian / medium (8 cores), else small |

Low free disk space also lowers the recommendation. A graphics card (NVIDIA, AMD or Intel) speeds up the command model; speech recognition runs on the processor.

<p align="center"><img src="docs/models.svg" alt="Command model names sliding past" width="880"></p>

<details>
<summary><b>All 20 command models</b> (all can look at the screen)</summary>
<br>

**Download links:** MeMo downloads models by itself. To fetch one by hand, a command model needs both `model` and `vision`; a speech model needs every file listed under `all files`, in one folder. Then add it on **Models** with **Choose a folder**.

**Memory** is the computer's RAM. A graphics card is optional; **Graphics memory** is roughly what holds the whole model, for full speed.

| Model | Size | Memory | Graphics memory | Good for | Download links |
|---|---|---|---|---|---|
| Qwen3.5 0.8B | 740 MB | 4 GB | 4 GB | Smallest and fastest; often picks the wrong action | [model](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/resolve/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0/Qwen3.5-0.8B-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/resolve/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/tree/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0) |
| Qwen3.5 2B Uncensored | 1.9 GB | 6 GB | 4 GB | Does not refuse requests | [model](https://huggingface.co/mradermacher/Huihui-Qwen3.5-2B-abliterated-GGUF/resolve/7f5aee7d2dc4df18bd67eab85ea81e0bc2e98a2c/Huihui-Qwen3.5-2B-abliterated.Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/mradermacher/Huihui-Qwen3.5-2B-abliterated-GGUF/resolve/7f5aee7d2dc4df18bd67eab85ea81e0bc2e98a2c/Huihui-Qwen3.5-2B-abliterated.mmproj-f16.gguf?download=true) · [all files](https://huggingface.co/mradermacher/Huihui-Qwen3.5-2B-abliterated-GGUF/tree/7f5aee7d2dc4df18bd67eab85ea81e0bc2e98a2c) |
| Qwen3.5 2B | 1.9 GB | 6 GB | 4 GB | Light; fine for simple commands | [model](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/f6d5376be1edb4d416d56da11e5397a961aca8ae/Qwen3.5-2B-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/f6d5376be1edb4d416d56da11e5397a961aca8ae/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/tree/f6d5376be1edb4d416d56da11e5397a961aca8ae) |
| Ministral 3 3B | 3.0 GB | 8 GB | 6 GB | Light, with reliable tool use | [model](https://huggingface.co/unsloth/Ministral-3-3B-Instruct-2512-GGUF/resolve/7564922f37fa5bbb62b87f09a55c12f1f91d7a6a/Ministral-3-3B-Instruct-2512-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/Ministral-3-3B-Instruct-2512-GGUF/resolve/7564922f37fa5bbb62b87f09a55c12f1f91d7a6a/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/Ministral-3-3B-Instruct-2512-GGUF/tree/7564922f37fa5bbb62b87f09a55c12f1f91d7a6a) |
| Qwen3.5 4B Uncensored | 3.4 GB | 8 GB | 6 GB | Does not refuse requests | [model](https://huggingface.co/mradermacher/Huihui-Qwen3.5-4B-abliterated-GGUF/resolve/9d3aebb998fcf084086a3d1c60c31035fcfbf8e1/Huihui-Qwen3.5-4B-abliterated.Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/mradermacher/Huihui-Qwen3.5-4B-abliterated-GGUF/resolve/9d3aebb998fcf084086a3d1c60c31035fcfbf8e1/Huihui-Qwen3.5-4B-abliterated.mmproj-f16.gguf?download=true) · [all files](https://huggingface.co/mradermacher/Huihui-Qwen3.5-4B-abliterated-GGUF/tree/9d3aebb998fcf084086a3d1c60c31035fcfbf8e1) |
| Qwen3.5 4B | 3.4 GB | 8 GB | 6 GB | Balanced accuracy and speed | [model](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/e87f176479d0855a907a41277aca2f8ee7a09523/Qwen3.5-4B-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/e87f176479d0855a907a41277aca2f8ee7a09523/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/tree/e87f176479d0855a907a41277aca2f8ee7a09523) |
| Gemma 4 E2B | 4.1 GB | 8 GB | 6 GB | Google's small model; quick and capable | [model](https://huggingface.co/unsloth/gemma-4-E2B-it-GGUF/resolve/0314792d7f1f7e229411f620751375812bb9faf2/gemma-4-E2B-it-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/gemma-4-E2B-it-GGUF/resolve/0314792d7f1f7e229411f620751375812bb9faf2/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/gemma-4-E2B-it-GGUF/tree/0314792d7f1f7e229411f620751375812bb9faf2) |
| Gemma 4 E4B | 6.0 GB | 8 GB | 8 GB | Good all-rounder with strong vision | [model](https://huggingface.co/unsloth/gemma-4-E4B-it-GGUF/resolve/bfc15c382204943c3a8fff0c750b94ae2364d7a3/gemma-4-E4B-it-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/gemma-4-E4B-it-GGUF/resolve/bfc15c382204943c3a8fff0c750b94ae2364d7a3/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/gemma-4-E4B-it-GGUF/tree/bfc15c382204943c3a8fff0c750b94ae2364d7a3) |
| Ministral 3 8B | 6.1 GB | 16 GB | 8 GB | Balanced, with reliable tool use | [model](https://huggingface.co/unsloth/Ministral-3-8B-Instruct-2512-GGUF/resolve/3731507ec3e867db16d620f73e14d689125758f4/Ministral-3-8B-Instruct-2512-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/Ministral-3-8B-Instruct-2512-GGUF/resolve/3731507ec3e867db16d620f73e14d689125758f4/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/Ministral-3-8B-Instruct-2512-GGUF/tree/3731507ec3e867db16d620f73e14d689125758f4) |
| Qwen3.5 9B Uncensored | 6.5 GB | 16 GB | 8 GB | Does not refuse requests | [model](https://huggingface.co/mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF/resolve/419ca34f424adbd9276c09e0271cb6b718e8da1d/Huihui-Qwen3.5-9B-abliterated.Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF/resolve/419ca34f424adbd9276c09e0271cb6b718e8da1d/Huihui-Qwen3.5-9B-abliterated.mmproj-f16.gguf?download=true) · [all files](https://huggingface.co/mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF/tree/419ca34f424adbd9276c09e0271cb6b718e8da1d) |
| Qwen3.5 9B | 6.6 GB | 16 GB | 8 GB | Most accurate; wants a graphics card | [model](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/3885219b6810b007914f3a7950a8d1b469d598a5/Qwen3.5-9B-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/3885219b6810b007914f3a7950a8d1b469d598a5/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/tree/3885219b6810b007914f3a7950a8d1b469d598a5) |
| GLM-4.6V Flash | 8.0 GB | 16 GB | 12 GB | Built to read screens and use tools | [model](https://huggingface.co/unsloth/GLM-4.6V-Flash-GGUF/resolve/c78a0727cb5ee489db2f218a212f613943023ee8/GLM-4.6V-Flash-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/GLM-4.6V-Flash-GGUF/resolve/c78a0727cb5ee489db2f218a212f613943023ee8/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/GLM-4.6V-Flash-GGUF/tree/c78a0727cb5ee489db2f218a212f613943023ee8) |
| Ministral 3 14B | 9.1 GB | 16 GB | 12 GB | Accurate mid-size model | [model](https://huggingface.co/unsloth/Ministral-3-14B-Instruct-2512-GGUF/resolve/9b948841b705cc11285ff274b84ba6c885908b19/Ministral-3-14B-Instruct-2512-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/Ministral-3-14B-Instruct-2512-GGUF/resolve/9b948841b705cc11285ff274b84ba6c885908b19/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/Ministral-3-14B-Instruct-2512-GGUF/tree/9b948841b705cc11285ff274b84ba6c885908b19) |
| Mistral Small 3.2 24B | 15.2 GB | 32 GB | 24 GB | Accurate and dependable | [model](https://huggingface.co/unsloth/Mistral-Small-3.2-24B-Instruct-2506-GGUF/resolve/b750ec2299225e492f1bd27cab88a0a595fa848f/Mistral-Small-3.2-24B-Instruct-2506-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/Mistral-Small-3.2-24B-Instruct-2506-GGUF/resolve/b750ec2299225e492f1bd27cab88a0a595fa848f/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/Mistral-Small-3.2-24B-Instruct-2506-GGUF/tree/b750ec2299225e492f1bd27cab88a0a595fa848f) |
| Qwen3.5 27B | 17.7 GB | 32 GB | 24 GB | Very accurate; wants 24 GB of graphics memory | [model](https://huggingface.co/unsloth/Qwen3.5-27B-GGUF/resolve/3221f178a6b842d04f1fb42f1c413534adcc0a6a/Qwen3.5-27B-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/Qwen3.5-27B-GGUF/resolve/3221f178a6b842d04f1fb42f1c413534adcc0a6a/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/Qwen3.5-27B-GGUF/tree/3221f178a6b842d04f1fb42f1c413534adcc0a6a) |
| Qwen3.6 27B | 17.7 GB | 32 GB | 24 GB | Excellent at multi-step work on the screen | [model](https://huggingface.co/unsloth/Qwen3.6-27B-GGUF/resolve/82d411acf4a06cfb8d9b073a5211bf410bfc29bf/Qwen3.6-27B-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/Qwen3.6-27B-GGUF/resolve/82d411acf4a06cfb8d9b073a5211bf410bfc29bf/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/Qwen3.6-27B-GGUF/tree/82d411acf4a06cfb8d9b073a5211bf410bfc29bf) |
| Gemma 4 26B-A4B | 18.1 GB | 32 GB | 24 GB | Very capable and quick for its size | [model](https://huggingface.co/unsloth/gemma-4-26B-A4B-it-GGUF/resolve/c099eb48e663fd284577b04978a94ffccb261841/gemma-4-26B-A4B-it-UD-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/gemma-4-26B-A4B-it-GGUF/resolve/c099eb48e663fd284577b04978a94ffccb261841/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/gemma-4-26B-A4B-it-GGUF/tree/c099eb48e663fd284577b04978a94ffccb261841) |
| Gemma 4 31B | 19.5 GB | 32 GB | 24 GB | Google's strongest; wants a large graphics card | [model](https://huggingface.co/unsloth/gemma-4-31B-it-GGUF/resolve/c1ac76e99d5513b141e8adde7288b85c3f9c32ec/gemma-4-31B-it-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/gemma-4-31B-it-GGUF/resolve/c1ac76e99d5513b141e8adde7288b85c3f9c32ec/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/gemma-4-31B-it-GGUF/tree/c1ac76e99d5513b141e8adde7288b85c3f9c32ec) |
| Qwen3.5 35B-A3B | 22.9 GB | 32 GB | 32 GB | Largest; for powerful computers | [model](https://huggingface.co/unsloth/Qwen3.5-35B-A3B-GGUF/resolve/bc014a17be43adabd7066b7a86075ff935c6a4e2/Qwen3.5-35B-A3B-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/Qwen3.5-35B-A3B-GGUF/resolve/bc014a17be43adabd7066b7a86075ff935c6a4e2/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/Qwen3.5-35B-A3B-GGUF/tree/bc014a17be43adabd7066b7a86075ff935c6a4e2) |
| Qwen3.6 35B-A3B | 23.0 GB | 32 GB | 32 GB | Newest large Qwen; strong at multi-step work | [model](https://huggingface.co/unsloth/Qwen3.6-35B-A3B-GGUF/resolve/a483e9e6cbd595906af30beda3187c2663a1118c/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf?download=true) · [vision](https://huggingface.co/unsloth/Qwen3.6-35B-A3B-GGUF/resolve/a483e9e6cbd595906af30beda3187c2663a1118c/mmproj-F16.gguf?download=true) · [all files](https://huggingface.co/unsloth/Qwen3.6-35B-A3B-GGUF/tree/a483e9e6cbd595906af30beda3187c2663a1118c) |

The uncensored ones are [abliterated by huihui-ai](https://huggingface.co/huihui-ai). What MeMo may do, and what it asks about first, is the same with every model.

</details>

<p align="center"><img src="docs/speech.svg" alt="A voice wave turning into text" width="880"></p>

<details>
<summary><b>All 19 speech models</b> (they run on the processor)</summary>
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
<summary><b>The 46 permission groups on the Access page</b></summary>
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
| Documents and search | Search your indexed documents and your computer |
| Installed programs | Start any installed program |
| Workflows | Start your saved workflows |
| Browser agent | Operate web pages in MeMo's own browser |
| Web search | Send searches to the internet |
| Agents team | Let specialist agents work together |
| Projects | Read and change projects |
| Window elements | Read open windows and press their buttons |
| Find by meaning | Search inside your files by subject |
| Plugins | Use the abilities of installed plugins |
| Reports | Write chart reports |
| Documents | Write, convert and compare documents and slides |
| Data and spreadsheets | Analyze data files and edit copies of Excel files |
| Audio and video | Cut and join recordings, and speak text into files |
| File conversion and backup | Make converted copies and backups |
| Coding and Git | Read projects, propose code, run tests, commit and push |
| Terminal and sandbox | Run command lines, and code in a sandbox |
| API and databases | Send web requests and read database files |
| Archives | Look at folder sizes, pack and extract archives |
| Knowledge graph and timeline | Look up connections and past events |
| Activity insights | Sum up how MeMo was used |
| Software | See, install and remove programs |
| Network and cleanup | Check the connection and measure what takes space |
| Pictures | Make and change pictures |
| Connected services | Send text to services you connected |
| Run programs | Any command, with arguments |
| Memory | Remember and forget facts |

</details>

| Listener | Reachable from | Protection |
|---|---|---|
| Local model | this computer | a random key for each start |
| Local API (off by default) | this computer | token, rate limit, web pages refused |
| Phone companion (off by default) | private network | TLS, one-time pairing code, a token per phone |

In local mode nothing leaves the computer except what you ask for: model downloads, web search and browsing, services you connected, plugins with the network permission and Git push. Details: [security and privacy](docs/SECURITY.md).

## ⚙️ Settings

Appearance, voice, approvals and the AI are set on the **Settings** page and kept in
`config/settings.json`. Every key, environment variable and permission is listed in
[configuration](docs/CONFIGURATION.md).

## 🔌 Local API

Off until you turn it on in **Settings**. Programs on the same computer can then send commands with the token shown there:

```bash
curl -H "Authorization: Bearer TOKEN" -d '{"text": "open the calculator"}' http://127.0.0.1:8737/command
curl -H "Authorization: Bearer TOKEN" http://127.0.0.1:8737/status
```

It accepts 30 requests a minute. Permissions apply, and actions that need approval still wait for you in the window. Keep the token private.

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
| A tool says it is switched off | Check **Access**, or **Toolbox → Control centre** |
| The phone cannot connect | Same network, allow port 8738 in the firewall, accept the certificate |
| Settings or data are damaged | **Toolbox → Diagnostics and recovery**: repair, restore or reset |
| Anything else | **Diagnostics and recovery → Report**: versions, health and the end of the log, without keys |

## 🧑‍💻 Developing

```text
memo/
├── ai/        model catalogue, downloads, llama.cpp engine, chat client
├── core/      agent loop, audit, undo, schedules, local API, companion server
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
| 🧩 [Plugins](docs/plugins.md) | 🏗️ [Architecture](docs/ARCHITECTURE.md) |
| 🧑‍💻 [Developing](docs/DEVELOPING.md) | 🤝 [Contributing](CONTRIBUTING.md) |
| 🛡️ [Security and privacy](docs/SECURITY.md) | 📊 [State of the features](docs/STATUS.md) |
| 📝 [Changelog](CHANGELOG.md) | ⚖️ [Third-party licences](docs/LICENSES.md) |

> [!IMPORTANT]
> "Implemented" does not yet mean proven in real use: the automated tests run on Linux, and on Windows only through Wine; nothing was tried on a real Windows or with a real microphone. See [state of the features](docs/STATUS.md).

The window uses [Vazirmatn](https://github.com/rastikerdar/vazirmatn) and [Google Sans](https://github.com/googlefonts/googlesans), both under the SIL Open Font License (copies in `memo/ui/fonts`).

<p align="center"><sub>Made by <a href="https://github.com/iMaBoLi">iMaBoLi</a></sub></p>
