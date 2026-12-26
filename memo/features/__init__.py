"""The Toolbox: features that are built on the same frame."""

from memo.features import (
    clipboard,
    developer,
    flows,
    focus,
    knowledge,
    launcher,
    mission,
    profiles,
    rules,
    search,
    sessions,
    templates,
    textactions,
    workspaces,
)

FEATURES = (clipboard.Clipboard, textactions.TextActions, knowledge.Knowledge, search.Search,
            launcher.Launcher, mission.Mission, developer.Developer, flows.Workflows,
            rules.Rules, templates.Templates, profiles.Profiles,
            focus.Focus, workspaces.Workspaces, sessions.Sessions)
