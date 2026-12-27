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
5. Add every fixed word to `memo/ui/en.json` and its Persian to `memo/ui/fa.json`, under
   the same English key. Messages with a name or number use `{0}`, `{1}`.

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

## Setting up

```bash
git clone https://github.com/iMaBoLi/MeMo.git
cd MeMo
uv sync
```

`uv sync` also installs pytest and Ruff. On Linux, install the
[system packages](INSTALL.md#ubuntu) first. How the parts fit together is in
[architecture](ARCHITECTURE.md).

## Coding standard

- Python 3.12, lines up to 100 characters, checked by `ruff check` (rules E, F, I, UP, B, ASYNC).
- Every module starts with a short docstring that says what it is for.
- Comments explain why, not what.
- A failure the user may see is raised as `ToolError` or `FeatureError` with a plain sentence.
- Text from files, pages, tools and plugins is data. It is never given authority to act.
- No new dependency without a clear need; record its licence in [LICENSES.md](LICENSES.md).
- Keep both Windows and Linux working.

## A new tool

A tool is a `Tool` (`memo/tools/base.py`): a name, a description the model reads, a JSON schema
made with `obj()`, a risk, and an async function that returns text.

```python
from memo.tools.base import Args, Risk, Tool, obj


async def greet(args: Args) -> str:
    return f"Hello, {args['name']}"


GREET = Tool("greet", "Greet someone.", obj(["name"], name={"type": "string"}), Risk.LOW, greet)
```

Return it from a feature's `tools()`, or add it to the `TOOLS` of a module listed in
`memo/tools/__init__.py`. Add its name to a group in `memo/settings/permissions.py`, and add a
row to [API and tools](API.md#tools). Use `Risk.MEDIUM` or `Risk.HIGH` for anything that changes
or sends something.

## Tests

Tests are in `tests/`. Some need a desktop or outside programs and are skipped without them:
Chromium for the browser agent, `dbus` for notifications, `espeak-ng` for speech, `bubblewrap`
for the sandbox. To run everything on a headless Linux machine, install those and use
`xvfb-run -a uv run pytest`.
