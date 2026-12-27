# Developing MeMo

| Folder | Contents |
|---|---|
| `memo/ai` | model catalogue, downloads, the llama.cpp engine, the chat client |
| `memo/core` | the agent loop, audit, undo, schedules, local API, phone companion server |
| `memo/tools` | tools the model can call |
| `memo/features` | Toolbox pages |
| `memo/settings` | settings, preferences, permissions, data migration |
| `memo/ui` | the window (plain HTML, CSS, JavaScript) and translations |

## A new Toolbox page

1. Make `memo/features/name.py` with a class based on `Feature` (`memo/features/base.py`):
   `id`, `title`, `summary`, `group`; `page()` returns blocks; `act_<name>(args)` handles buttons
   and forms; `tools()` adds tools for the model; `tick`, `observe` and `close` are optional.
2. Add the class to `FEATURES` in `memo/features/__init__.py`.
3. Add its how-to to `memo/features/guides.py`.
4. Every new tool needs a group in `memo/settings/permissions.py`, or it stays off.
5. Add the Persian of every fixed word to `PERSIAN` in `memo/ui/i18n.js`. Messages with a
   name or number use `{0}`, `{1}`.

## Data

Keep files through `self.store(default, name)`. When a format changes, add a step to
`memo/settings/migration.py`.

## Checks

```bash
uv run ruff check .
uv run pytest
# The window's scripts share one scope, so check them together too.
cat memo/ui/i18n.js memo/ui/app.js memo/ui/toolbox.js > /tmp/window.js && node --check /tmp/window.js
uv run python scripts/preview.py --ready
```

See [plugins.md](plugins.md) to extend MeMo without changing it.
