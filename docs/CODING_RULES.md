# Coding rules

## General
- Keep it simple; do not build what is not needed yet.
- Code, comments, documentation, UI text, and commit messages are in English.
- Each file has one clear responsibility.
- Add a dependency only for a clear reason.

## Python
- Version 3.12 or newer; manage dependencies with `uv`.
- Type hints on all functions.
- Format and lint with `ruff`, test with `pytest`.
- No bare `except`; log errors and return an understandable message.
- Use `logging` instead of `print` (command-line output is the exception).

## Assistant tools
- Validate every tool input before running it.
- Never use `shell=True`; run commands as argument lists.
- Every command execution has a timeout.
- Keep OS-specific code separate from core logic.

## Testing
- Every tool and the permission logic have tests.
- Tests must not perform real or destructive actions on the system (mock them).

## Git
- Small commits using Conventional Commits, e.g. `feat: add volume tool`.
- Tests and lint pass before pushing.
- Never force-push `main`.
