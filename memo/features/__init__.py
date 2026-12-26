"""The Toolbox: features that are built on the same frame."""

from memo.features import (
    clipboard,
    developer,
    knowledge,
    launcher,
    mission,
    search,
    textactions,
)

FEATURES = (clipboard.Clipboard, textactions.TextActions, knowledge.Knowledge, search.Search,
            launcher.Launcher, mission.Mission, developer.Developer)
