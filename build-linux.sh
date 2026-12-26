#!/usr/bin/env bash
# Build MeMo on Ubuntu (22.04 or newer): ./build-linux.sh
# Run it as your normal user, from the desktop: the self-test opens a window.
set -Eeuo pipefail

cd "$(dirname "$(readlink -f "$0")")"

step() { printf '\n\033[1;36m[%s/5] %s\033[0m\n' "$1" "$2"; }
fail() { printf '\n\033[1;31m%s\033[0m\n' "$1" >&2; exit 1; }
trap 'fail "The build failed. The reason is above."' ERR

[ "$(id -u)" -ne 0 ] || fail "Do not run this with sudo. It asks for the password when it needs it."
command -v apt-get >/dev/null || fail "This script is for Ubuntu and other systems with apt."
[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] || fail "No desktop session found. Run this in a terminal on the desktop."

step 1 "System packages"
# Sound, keyboard control, what the Qt window needs, and what the AI engine needs.
packages=(
    curl binutils libportaudio2 xdotool pulseaudio-utils libgomp1 libvulkan1
    libegl1 libgl1 libnss3 libdbus-1-3 libfontconfig1 libxkbcommon-x11-0 libxkbfile1
    libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0
    libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 libxcomposite1 libxdamage1 libxrandr2 libxtst6
)
# Ubuntu 24.04 renamed the ALSA library.
if apt-cache show libasound2t64 >/dev/null 2>&1; then
    packages+=(libasound2t64)
else
    packages+=(libasound2)
fi
missing=()
for package in "${packages[@]}"; do
    [[ "$(dpkg-query -W -f='${Status}' "$package" 2>/dev/null)" == *"ok installed"* ]] || missing+=("$package")
done
if [ ${#missing[@]} -gt 0 ]; then
    sudo apt-get update
    sudo apt-get install -y "${missing[@]}"
fi

step 2 "uv, the Python manager"
export PATH="$HOME/.local/bin:$PATH"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh

step 3 "Python 3.12 and the libraries"
uv python install 3.12
uv sync --python 3.12

step 4 "Tests"
uv run pytest -q

step 5 "Build MeMo and let it test itself"
uv run --with pyinstaller python scripts/build_exe.py

# A menu entry with the icon; copy it to ~/.local/share/applications to see MeMo in the menu.
cat > dist/MeMo/MeMo.desktop <<ENTRY
[Desktop Entry]
Type=Application
Name=MeMo
Exec="$PWD/dist/MeMo/MeMo"
Icon=$PWD/dist/MeMo/_internal/memo/ui/icon.png
Categories=Utility;
ENTRY

printf '\n\033[1;32mReady: %s\033[0m\n' "$PWD/dist/MeMo/MeMo"
