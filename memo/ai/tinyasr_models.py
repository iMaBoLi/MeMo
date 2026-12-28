"""TinyASR (https://huggingface.co/TelegramMessenger/TinyASR): one small model file per language group.

Every language (and variant) of every file is listed as a speech model of its own, because the
library recognizes exactly one language at a time. Models of one group share its files.
"""

from collections import Counter

REPO = "TelegramMessenger/TinyASR"
REVISION = "7a22af6ecb5b28aab96afb92be6b528b079a4d7d"
PREFIX = "tinyasr-"
VAD = ("models/silero_vad.onnx.gz", 1936861)

# (group, bytes of its model file, the language codes the file names)
PACKS = (
    ("am", 36730123, "am"),
    ("ar", 31288180, "ar ar-EG ar-Levantine ar-Gulf ar-IQ ar-MA ar-DZ ar-TN ar-LY ar-SD ar-YE ar-MR"),
    ("be", 36771925, "be"),
    ("bg-sr-hr-bs-sl-mk", 36792910, "bg sr sr_latn hr bs sl mk"),
    ("bn", 35834382, "bn"),
    ("el", 35845004, "el"),
    ("en-es-it-pt", 32201841, "en es it pt"),
    ("en-fa", 30111631, "en fa"),
    ("en-km", 30127841, "en km"),
    ("en-ru-uk", 33400935, "en ru uk"),
    ("fa", 35815690, "fa"),
    ("fr-de", 32274593, "fr de"),
    ("gu-bn-pa-si-or-as", 38290793, "gu bn pa si or as"),
    ("he", 37799563, "he"),
    ("hi-mr-ur", 31845582, "hi hi-Deva mr mr-Deva ur"),
    ("hu-fi-et", 37774766, "hu fi et"),
    ("id-ms", 31307736, "id ms"),
    ("ja", 38764152, "ja ja-Hira ja-Kana"),
    ("ka-hy", 36813389, "ka hy"),
    ("kk-ky", 37766858, "kk ky"),
    ("ko", 37771646, "ko"),
    ("ku", 36787158, "ku-Kurmanji ku-Sorani"),
    ("lt-lv", 36807639, "lt lv"),
    ("mn", 36715471, "mn"),
    ("my", 35838550, "my"),
    ("nl-sv-no-da-is-af", 38278216, "nl sv no-Bokmål no-Nynorsk da is af"),
    ("pl-cs-sk", 31813763, "pl cs sk"),
    ("ro-sq", 36809390, "ro sq"),
    ("ta-te-kn-ml", 38749394, "ta te kn ml"),
    ("tg", 36742394, "tg"),
    ("th-lo", 36804870, "th lo"),
    ("tk", 36778359, "tk"),
    ("tr-az", 31313496, "tr az"),
    ("tt-ba", 37754681, "tt ba"),
    ("uz", 34192838, "en uz-Latn uz-Latin-Russian uz-Cyrl"),
    ("vi", 36794068, "vi"),
    ("yue", 39728127, "yue"),
    ("zh", 37248428, "zh-Hans zh-Hant"),
)

NAMES = {
    "am": "Amharic", "ar": "Arabic", "be": "Belarusian", "bg": "Bulgarian", "sr": "Serbian",
    "sr_latn": "Serbian, Latin", "hr": "Croatian", "bs": "Bosnian", "sl": "Slovenian", "mk":
    "Macedonian", "bn": "Bengali", "el": "Greek", "en": "English", "es": "Spanish", "it":
    "Italian", "pt": "Portuguese", "fa": "Persian", "km": "Khmer", "ru": "Russian", "uk":
    "Ukrainian", "fr": "French", "de": "German", "gu": "Gujarati", "pa": "Punjabi", "si":
    "Sinhala", "or": "Odia", "as": "Assamese", "he": "Hebrew", "hi": "Hindi", "mr": "Marathi",
    "ur": "Urdu", "hu": "Hungarian", "fi": "Finnish", "et": "Estonian", "id": "Indonesian",
    "ms": "Malay", "ja": "Japanese", "ka": "Georgian", "hy": "Armenian", "kk": "Kazakh", "ky":
    "Kyrgyz", "ko": "Korean", "ku": "Kurdish", "lt": "Lithuanian", "lv": "Latvian", "mn":
    "Mongolian", "my": "Burmese", "nl": "Dutch", "sv": "Swedish", "no": "Norwegian", "da":
    "Danish", "is": "Icelandic", "af": "Afrikaans", "pl": "Polish", "cs": "Czech", "sk":
    "Slovak", "ro": "Romanian", "sq": "Albanian", "ta": "Tamil", "te": "Telugu", "kn":
    "Kannada", "ml": "Malayalam", "tg": "Tajik", "th": "Thai", "lo": "Lao", "tk": "Turkmen",
    "tr": "Turkish", "az": "Azerbaijani", "tt": "Tatar", "ba": "Bashkir", "uz": "Uzbek", "vi":
    "Vietnamese", "yue": "Cantonese", "zh": "Chinese"
}


def entries():
    """(id, title, group, files, language) of every TinyASR speech model."""
    count = Counter(code for _, _, codes in PACKS for code in codes.split())
    for pack, size, codes in PACKS:
        files = ((f"models/{pack}.tzf.gz", size), VAD)
        for code in codes.split():
            base, _, variant = code.partition("-")
            title = f"TinyASR {NAMES[base]}" + (f" {variant}" if variant else "")
            if count[code] > 1:
                title += f" ({pack})"
            yield f"{PREFIX}{pack}-{code}", title, pack, files, code
