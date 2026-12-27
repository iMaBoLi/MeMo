# Installation

- [Requirements](#requirements)
- [Ready-made Windows program](#ready-made-windows-program)
- [Run from the source](#run-from-the-source)
- [Build a standalone app](#build-a-standalone-app)
- [Models](#models)
- [Troubleshooting](#troubleshooting)

## Requirements

| | |
|---|---|
| System | Windows 10 or 11, or Ubuntu 22.04 or newer |
| Python | 3.12 or newer (uv can install it) |
| Memory | 4 GB at least; 8 GB or more recommended |
| Disk | About 2 GB for the smallest models and libraries; large models need over 20 GB more |
| Internet | For installing and downloading models; local use works without it afterwards |
| Microphone | For voice commands |

A graphics card is optional.

## Ready-made Windows program

Download `MeMo-1.2.2-windows-x64.zip` from the
[latest release](https://github.com/iMaBoLi/MeMo/releases/latest), unpack it into a folder you can
write to (not `Program Files`) and run `MeMo/MeMo.exe`. Keep `_internal` next to it. The program is
not signed, so Windows may warn about an unknown publisher. The window needs the Microsoft Edge
WebView2 Runtime, which Windows 11 and updated Windows 10 already have. MeMo downloads its models
on first start. There is no ready-made Linux program.

## Run from the source

Install [Git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/getting-started/installation/).

### Windows

```bat
git clone https://github.com/iMaBoLi/MeMo.git
cd MeMo
uv sync
uv run memo
```

MeMo draws its window with Microsoft Edge WebView2 and offers to install it if it is missing.

### Ubuntu

```bash
sudo apt-get install -y git curl libportaudio2 xdotool xclip pulseaudio-utils libgomp1 \
  libvulkan1 libegl1 libgl1 libnss3 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 \
  libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0 libxcb-xkb1
git clone https://github.com/iMaBoLi/MeMo.git
cd MeMo
uv sync
uv run memo
```

Screen control needs an X11 session, not Wayland. MeMo does not run as root or administrator.

### Optional programs

| Program | Needed for |
|---|---|
| Chromium, Chrome or Edge | Browser agent |
| `bubblewrap` (Linux) | Code sandbox |
| `espeak-ng` (Linux) | Speaking answers and text into files |
| `dbus` tools (Linux) | Reading notifications |
| Git | Coding studio and Git pages |

A page says so when something it needs is missing.

## Build a standalone app

The build installs what is missing, runs the tests and writes the app to `dist/MeMo`. A build
runs only on the kind of system that made it.

```bat
powershell -ExecutionPolicy Bypass -File build.ps1 -Terminal
```

```bash
./build-linux.sh
```

On Windows, `powershell -ExecutionPolicy Bypass -STA -File build.ps1` shows a window with a
button instead. Start `MeMo.exe` in `dist/MeMo` (the file has that name on Linux too). If you
built as root, give the folder to your user: `chown -R USER dist/MeMo`.

## Models

The first screen downloads what you pick from Hugging Face into `models/`, and the engine that
runs command models into `engine/`. Both continue after an interrupted download. To install on a
computer without internet, copy those two folders, or use **Choose a folder** on **Models**.

## Updating

```bash
git pull
uv sync
```

Settings and data are kept. MeMo updates old data when it starts and keeps a copy in
`data/backups`. For a built app, build again and copy `config`, `data`, `models` and `engine`
from the old folder.

## Uninstalling

Turn off **Start with Windows**, then delete the folder. Everything MeMo saved is inside it
(from the source: `portable/`, or the folder in `MEMO_DATA_DIR`).

## Troubleshooting

| Problem | What to do |
|---|---|
| "The model could not start" | Not enough memory: choose a smaller model; see `logs/engine.log` |
| A download fails | Check the connection or VPN and free disk space, then try again |
| It does not hear you | Pick the microphone and raise the sensitivity in **Settings → Voice** |
| `PortAudio library not found` | `sudo apt-get install libportaudio2` |
| The window does not open on Linux (`xcb` plugin) | Install the `libxcb-*` packages above |
| Clicks or typing do nothing on Linux | Log in with an X11 session and install `xdotool` |
| "MeMo keeps its files next to itself" | Move the folder somewhere your user can write |
| The phone cannot connect | Same network, allow port 8738 in the firewall, accept the certificate |
| Settings or data are damaged | **Toolbox → Diagnostics and recovery**: repair, restore or reset |

For a report, use **Diagnostics and recovery → Report**, or look in `logs/memo.log`.
