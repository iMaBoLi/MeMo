"""One place for what MeMo works with: models, tools and agents.

Each tool can be switched off by itself, on top of the permission groups. Switching
one back on never gives more than its group allows.
"""

from memo.features.agents import SPECIALISTS
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    heading,
    item,
    items,
    note,
)
from memo.settings import config, permissions


class Center(Feature):
    id = "center"
    title = "Control centre"
    summary = "Models, tools and agents in one place"
    group = "System"

    def _data(self):
        return self.store({"blocked": []})

    def blocked(self) -> set[str]:
        return set(self._data().load()["blocked"])

    def _tools(self) -> list:
        """Every tool MeMo has now, including the ones that are switched off."""
        return sorted(self.hub.controller._tools.values(), key=lambda tool: tool.name)

    def page(self):
        settings = config.load_settings()
        blocked = self.blocked()
        usable = self.hub.allowed_tools()
        rows = []
        for tool in self._tools():
            off = tool.name in blocked
            state = "Off" if off else "On" if tool.name in usable else "Off by permission"
            rows.append(item(
                tool.name,
                f"{permissions.title_of(tool.name)}\n{tool.description}",
                button("Allow", "allow", name=tool.name) if off
                else button("Revoke", "revoke", name=tool.name),
                badge=state))
        return [
            heading("Models in use"),
            items([item(settings.llm_model, ""),
                   item(settings.stt_model if settings.local else settings.transcribe_model, "")],
                  ""),
            heading("Agents"),
            items([item(name, f"{role}\n{', '.join(tools) or '-'}")
                   for name, (role, tools) in SPECIALISTS.items()], ""),
            heading("Tools"),
            note("A tool you revoke here is not offered to the model until you allow it again."),
            buttons(button("Allow all", "allow_all")),
            items(rows, "Tools appear when MeMo is ready."),
        ]

    def _save(self, blocked: set[str]) -> None:
        self._data().save({"blocked": sorted(blocked)})

    def act_revoke(self, args):
        name = str(args.get("name", ""))
        if name not in self.hub.controller._tools:
            raise FeatureError("There is no such tool.")
        self._save(self.blocked() | {name})
        return "Saved."

    def act_allow(self, args):
        self._save(self.blocked() - {str(args.get("name", ""))})
        return "Saved."

    def act_allow_all(self, _):
        self._save(set())
        return "Saved."
