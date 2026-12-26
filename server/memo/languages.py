"""The languages that can be spoken and typed to MeMo. The window itself is English.

Which of them are offered depends on the speech models on this computer.
"""

from collections.abc import Iterable

AUTOMATIC = "Automatic"  # the speech model tells the language of every sentence
# name -> the code Whisper uses
CODES = {
    "Persian": "fa",
    "English": "en",
    "Arabic": "ar",
    "Turkish": "tr",
    "Urdu": "ur",
    "Hindi": "hi",
    "German": "de",
    "French": "fr",
    "Spanish": "es",
    "Italian": "it",
    "Portuguese": "pt",
    "Dutch": "nl",
    "Russian": "ru",
    "Chinese": "zh",
    "Japanese": "ja",
    "Korean": "ko",
}
DEFAULT = "Persian"


def known(name: str | None) -> str:
    return name if name in CODES or name == AUTOMATIC else DEFAULT


def supports(model_languages: tuple[str, ...], language: str) -> bool:
    """A model with no list of its own is multilingual."""
    return not model_languages or language in model_languages


def offered(models: Iterable[tuple[str, ...]]) -> list[str]:
    """What can be chosen, given the language lists of the speech models."""
    found = list(models)
    if any(not listed for listed in found):
        return [*CODES, AUTOMATIC]
    return [name for name in CODES if any(name in listed for listed in found)]
