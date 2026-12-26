#!/usr/bin/env bash
# Build MeMo on Ubuntu (22.04 or newer): ./build-linux.sh
# Any terminal works: as a normal user or as root, with or without a desktop (SSH, server,
# container). The screen shows progress only; everything the tools print goes to build.log.
set -Eeuo pipefail

cd "$(dirname "$(readlink -f "$0")")"
export PATH="$HOME/.local/bin:$PATH"
LOG="$PWD/build.log"
OUTPUT="$PWD/dist/MeMo/MeMo.exe"

fail() { printf '\n\033[1;31m%s\033[0m\n' "$1" >&2; exit 1; }
command -v apt-get >/dev/null || fail "This script is for Ubuntu and other systems with apt."

# Root installs packages itself; anyone else goes through sudo (asked for before the animation).
# Nothing may ask a question: it would be drawn over the progress screen.
as_root() {
    local quiet=(env DEBIAN_FRONTEND=noninteractive NEEDRESTART_SUSPEND=1)
    if [ "$(id -u)" -eq 0 ]; then
        "${quiet[@]}" "$@"
    else
        sudo -n "${quiet[@]}" "$@"
    fi
}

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

# ---- The steps -----------------------------------------------------------------------------

step_packages() {
    [ ${#missing[@]} -gt 0 ] || return 0
    as_root apt-get update
    # The new names are only known once the package lists are there.
    for i in "${!missing[@]}"; do
        if [[ " ${renamed[*]} " == *" ${missing[i]} "* ]] && apt-cache show "${missing[i]}t64" >/dev/null 2>&1; then
            missing[i]+=t64
        fi
    done
    as_root apt-get install -y "${missing[@]}"
}

step_uv() {
    command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
}

step_libraries() {
    uv python install 3.12
    uv sync --python 3.12
}

step_tests() {
    uv run pytest -q
}

step_program() {
    uv run --with pyinstaller python scripts/build_exe.py
    # A menu entry with the icon; copy it to ~/.local/share/applications to see MeMo in the menu.
    cat > dist/MeMo/MeMo.desktop <<ENTRY
[Desktop Entry]
Type=Application
Name=MeMo
Exec="$OUTPUT"
Icon=$PWD/dist/MeMo/_internal/memo/ui/icon.png
Categories=Utility;
ENTRY
    # Built with sudo: hand the files back, so MeMo can write next to itself.
    if [ "$(id -u)" -eq 0 ] && [ -n "${SUDO_UID:-}" ]; then
        for made in .venv .pytest_cache build dist portable selftest.txt build.log; do
            [ ! -e "$made" ] || chown -R "$SUDO_UID:$SUDO_GID" "$made"
        done
    fi
}

# Function, title, and how many seconds it usually takes (only to pace the bar).
STEPS=(step_packages step_uv step_libraries step_tests step_program)
TITLES=("System packages" "Python manager" "Libraries" "Tests" "Building MeMo")
ESTIMATES=(40 8 60 10 120)

# ---- The screen ----------------------------------------------------------------------------

ANIMATE=0
if [ -t 1 ] && [ "${TERM:-dumb}" != dumb ]; then ANIMATE=1; fi

SPIN=(⠋ ⠙ ⠹ ⠸ ⠼ ⠴ ⠦ ⠧ ⠇ ⠏)
WAVE=(▁ ▂ ▃ ▄ ▅ ▆ ▇ ▆ ▅ ▄ ▃ ▂)
COLORS=(99 98 105 69 75 39 45 44) # violet to cyan, the colors of the icon
pid=""

banner() {
    local art=(
        "  █▀▄▀█ █▀▀ █▀▄▀█ █▀█"
        "  █ ▀ █ ██▄ █ ▀ █ █▄█"
    )
    printf '\n'
    for line in "${art[@]}"; do
        printf '\033[1;38;5;%sm%s\033[0m\n' "${COLORS[2]}" "$line"
        if [ "$ANIMATE" -eq 1 ]; then sleep 0.15; fi
    done
    printf '  \033[2mBuilder · version %s\033[0m\n\n' \
        "$(sed -n 's/^__version__ = "\(.*\)"/\1/p' memo/__init__.py)"
}

clock() { printf '%02d:%02d' $(($1 / 60)) $(($1 % 60)); }

# The width of the terminal now; it can change while building.
columns() {
    local size
    size=$(stty size 2>/dev/null </dev/tty) || size=""
    size=${size#* }
    if [[ "$size" =~ ^[0-9]+$ ]] && [ "$size" -gt 0 ]; then echo "$size"; else echo "${COLUMNS:-80}"; fi
}

# One line, redrawn in place: spinner, title, bar with a moving light, percent, wave, time.
# It must stay narrower than the terminal: a wrapped line cannot be redrawn.
draw() { # frame index title seconds
    local frame=$1 index=$2 title=$3 seconds=$4 bar="" wave="" i cols waves=6 width
    cols=$(columns)
    if [ "$cols" -lt 66 ]; then waves=0; fi
    # Besides the bar the line holds 32 characters, and the wave 8 more.
    width=$((cols - 33 - (waves ? 8 : 0)))
    if [ "$width" -gt 20 ]; then width=20; fi
    if [ "$width" -lt 0 ]; then width=0; fi
    local within=$((seconds * 100 / (seconds + ESTIMATES[index])))
    if [ "$within" -gt 95 ]; then within=95; fi
    local percent=$(((index * 100 + within) / ${#STEPS[@]}))
    local filled=$((percent * width / 100))
    for ((i = 0; i < width; i++)); do
        if [ "$i" -ge "$filled" ]; then
            bar+=$'\033[38;5;238m░'
        elif [ "$i" -eq $((frame % (filled + 1))) ]; then
            bar+=$'\033[97m█'
        else
            bar+=$'\033[38;5;'"${COLORS[i * ${#COLORS[@]} / width]}"'m█'
        fi
    done
    for ((i = 0; i < waves; i++)); do
        wave+=${WAVE[(frame + i * 2) % ${#WAVE[@]}]}
    done
    if [ "$waves" -gt 0 ]; then wave="  "$'\033[38;5;99m'"$wave"; fi
    if [ "$cols" -lt 34 ]; then
        printf '\r%s %3d%%\033[K' "${SPIN[frame % ${#SPIN[@]}]}" "$percent"
        return
    fi
    printf '\r  \033[38;5;45m%s\033[0m %-16s %s\033[0m %3d%%%s  \033[0;2m%s\033[0m\033[K' \
        "${SPIN[frame % ${#SPIN[@]}]}" "$title" "$bar" "$percent" "$wave" "$(clock "$seconds")"
}

# Stop a step and everything it started.
kill_tree() {
    local child
    for child in $(pgrep -P "$1" 2>/dev/null); do kill_tree "$child"; done
    kill "$1" 2>/dev/null || true
}

restore() { if [ "$ANIMATE" -eq 1 ]; then printf '\033[?7h\033[?25h'; fi; }
trap restore EXIT
trap '[ -z "$pid" ] || kill_tree "$pid"; printf "\n  Stopped.\n"; exit 130' INT TERM

run_step() { # index
    local index=$1 title=${TITLES[$1]} frame=0 status=0 start=$SECONDS
    (
        set -Eeuo pipefail
        printf '\n=== %s ===\n' "$title"
        "${STEPS[index]}"
    ) >>"$LOG" 2>&1 </dev/null &
    pid=$!
    if [ "$ANIMATE" -eq 1 ]; then
        while kill -0 "$pid" 2>/dev/null; do
            draw "$frame" "$index" "$title" $((SECONDS - start))
            frame=$((frame + 1))
            sleep 0.1
        done
    fi
    wait "$pid" || status=$?
    pid=""
    if [ "$ANIMATE" -eq 1 ]; then printf '\r\033[K'; fi
    if [ "$status" -ne 0 ]; then
        restore
        printf '  \033[1;31m✗\033[0m %s failed.\n\n' "$title"
        tail -n 5 "$LOG" | cut -c1-200 | sed 's/^/    /'
        printf '\n  Full log: %s\n' "$LOG"
        exit 1
    fi
    printf '  \033[1;32m✓\033[0m %-16s \033[2m%s\033[0m\n' "$title" "$(clock $((SECONDS - start)))"
}

# ---- Run -----------------------------------------------------------------------------------

: >"$LOG"
banner
if [ ${#missing[@]} -gt 0 ] && [ "$(id -u)" -ne 0 ]; then
    command -v sudo >/dev/null || fail "Installing packages needs sudo, or run this script as root."
    sudo -v || fail "Could not get permission to install the system packages."
fi
# No cursor, and no wrapping even if the window shrinks in the middle of a line.
if [ "$ANIMATE" -eq 1 ]; then printf '\033[?25l\033[?7l'; fi
for index in "${!STEPS[@]}"; do
    run_step "$index"
done

restore
printf '\n  \033[1;32m✓ MeMo is ready\033[0m  in %s\n  \033[1m%s\033[0m\n\n' "$(clock "$SECONDS")" "$OUTPUT"
if [ "$(id -u)" -eq 0 ] && [ -z "${SUDO_UID:-}" ]; then
    printf '  MeMo itself does not run as root. For another user: chown -R USER dist/MeMo\n\n'
fi
