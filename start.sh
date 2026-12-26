#!/bin/sh
# One command to set up and run MeMo on Linux or macOS.
set -e
cd "$(dirname "$0")/server"
if ! command -v uv >/dev/null 2>&1; then
    echo "Installing uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    PATH="$HOME/.local/bin:$PATH"
fi
# Ollama runs the command model on this computer.
if ! grep -qi '^MEMO_AI=gemini' ../.env 2>/dev/null && ! command -v ollama >/dev/null 2>&1; then
    echo "Installing Ollama..."
    if command -v brew >/dev/null 2>&1; then
        brew install ollama
    elif [ "$(uname)" = Linux ]; then
        curl -fsSL https://ollama.com/install.sh | sh
    fi
fi
exec uv run --no-dev memo start
