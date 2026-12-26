# Guide for coding agents

Read these before changing anything:

1. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
2. [docs/CODING_RULES.md](docs/CODING_RULES.md)
3. [docs/SECURITY.md](docs/SECURITY.md)
4. [docs/ROADMAP.md](docs/ROADMAP.md) — shows where the work stopped.

## Commands

Run inside `server/`:

```
uv run pytest
uv run ruff check .
uv run ruff format .
```

## Workflow

- Talk to the project owner in Persian (Farsi). Everything inside the repository is written in English.
- Changes requested by the owner are committed and pushed directly to `main`.
- Commit each finished step separately and **push it immediately**, so another agent can continue if work is interrupted.
- After each step, update the status in `docs/ROADMAP.md`.
- If a decision is listed as open in the architecture document, ask instead of guessing.
- Never write tokens, passwords, or API keys into code, commits, or documentation.
