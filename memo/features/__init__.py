"""The Toolbox: features that are built on the same frame."""

from memo.features import (
    clipboard,
    developer,
    flows,
    knowledge,
    launcher,
    mission,
    rules,
    search,
    templates,
    textactions,
)

FEATURES = (clipboard.Clipboard, textactions.TextActions, knowledge.Knowledge, search.Search,
            launcher.Launcher, mission.Mission, developer.Developer, flows.Workflows,
            rules.Rules, templates.Templates)
