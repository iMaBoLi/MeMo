#!/bin/sh
# One command to set up and run MeMo on Linux or macOS.
set -e
cd "$(dirname "$0")/server"
if ! command -v uv >/dev/null 2>&1; then
    echo "Installing uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    PATH="$HOME/.local/bin:$PATH"
fi
exec uv run --no-dev memo start
