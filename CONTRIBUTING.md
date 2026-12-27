# Contributing to MeMo

## Before you start

For a larger change, open an issue first and describe what you want to do. Set up the project as
in [developing](docs/DEVELOPING.md).

## Branches

`main` is the released code. Work on a branch of your own, named by what it does:
`fix/clipboard-crash`, `feat/calendar-page`, `docs/install`.

## Commits

One change per commit, with a short summary that starts with its kind:

```text
fix: the Toolbox did not load after a rename
feat: a calendar page
docs: explain the settings file
test: cover interrupted downloads
```

## Pull requests

1. Run the checks:
   ```bash
   uv run ruff check .
   uv run pytest
   ```
2. Update the documentation and, for anything a user notices, [CHANGELOG.md](CHANGELOG.md).
3. Add the Persian of new window text to `memo/ui/i18n.js`.
4. Open the pull request against `main` and fill in the template. Say which systems you tried.

Do not commit models, settings, logs, keys or build output.

## Bugs and security

Report bugs with the issue template. Do not put API keys or private text in a report. Report a
security problem privately through
[GitHub's security advisories](https://github.com/iMaBoLi/MeMo/security/advisories/new), not in
a public issue.
