#!/usr/bin/env bash
# Build MeMo on Ubuntu (22.04 or newer): ./build-linux.sh
# Any terminal works: as a normal user or as root, with or without a desktop (SSH, server,
# container).
set -Eeuo pipefail

cd "$(dirname "$(readlink -f "$0")")"

step() { printf '\n\033[1;36m[%s/5] %s\033[0m\n' "$1" "$2"; }
fail() { printf '\n\033[1;31m%s\033[0m\n' "$1" >&2; exit 1; }
trap 'fail "The build failed. The reason is above."' ERR

command -v apt-get >/dev/null || fail "This script is for Ubuntu and other systems with apt."

# Root installs packages itself; anyone else goes through sudo.
as_root() {
    if [ "$(id -u)" -eq 0 ]; then
        env DEBIAN_FRONTEND=noninteractive "$@"
    else
        command -v sudo >/dev/null || fail "Installing packages needs sudo, or run this script as root."
        sudo "$@"
    fi
}

step 1 "System packages"
# Sound, keyboard control, what the Qt window needs, and what the AI engine needs.
packages=(
    ca-certificates curl binutils libportaudio2 xdotool pulseaudio-utils libgomp1 libvulkan1
    libegl1 libgl1 libnss3 libdbus-1-3 libfontconfig1 libxkbcommon-x11-0 libxkbfile1
    libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0
    libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libxtst6
)
is_installed() { [[ "$(dpkg-query -W -f='${Status}' "$1" 2>/dev/null)" == *"ok installed"* ]]; }
# Ubuntu 24.04 added "t64" to some library names.
renamed=(libasound2 libglib2.0-0)
missing=()
for package in "${packages[@]}" "${renamed[@]}"; do
    is_installed "$package" || is_installed "${package}t64" || missing+=("$package")
done
if [ ${#missing[@]} -gt 0 ]; then
    as_root apt-get update
    # The new names are only known once the package lists are there.
    for i in "${!missing[@]}"; do
        if [[ " ${renamed[*]} " == *" ${missing[i]} "* ]] && apt-cache show "${missing[i]}t64" >/dev/null 2>&1; then
            missing[i]+=t64
        fi
    done
    as_root apt-get install -y "${missing[@]}"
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
Exec="$PWD/dist/MeMo/MeMo.exe"
Icon=$PWD/dist/MeMo/_internal/memo/ui/icon.png
Categories=Utility;
ENTRY

# Built with sudo: hand the files back, so MeMo can write next to itself.
if [ "$(id -u)" -eq 0 ] && [ -n "${SUDO_UID:-}" ]; then
    for made in .venv .pytest_cache build dist portable selftest.txt; do
        [ ! -e "$made" ] || chown -R "$SUDO_UID:$SUDO_GID" "$made"
    done
elif [ "$(id -u)" -eq 0 ]; then
    printf '\nMeMo itself does not run as root. To use it as another user: chown -R USER dist/MeMo\n'
fi

printf '\n\033[1;32mReady: %s\033[0m\n' "$PWD/dist/MeMo/MeMo.exe"
