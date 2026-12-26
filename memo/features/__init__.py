"""The Toolbox: features that are built on the same frame."""

from memo.features import clipboard, textactions

FEATURES = (clipboard.Clipboard, textactions.TextActions)
