"""The Toolbox: features that are built on the same frame."""

from memo.features import appearance, desktop, launcher, localization

FEATURES = (launcher.Launcher, appearance.Appearance, localization.Localization,
            desktop.Desktop)
