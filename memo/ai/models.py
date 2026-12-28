"""The local models MeMo can download, pinned to exact versions."""

from dataclasses import dataclass, replace
from pathlib import Path

from memo.ai import tinyasr_models as tinyasr

HUB = "https://huggingface.co"


@dataclass(frozen=True)
class Model:
    id: str
    kind: str  # "llm" (commands) or "stt" (speech to text)
    title: str
    repo: str
    revision: str
    files: tuple[tuple[str, int], ...]  # (name, bytes)
    ram_gb: int  # memory of a computer that runs it comfortably
    note: str  # one line for the model picker
    group: str = ""  # the heading it is listed under
    language: str = "en"  # what a speech model writes down

    @property
    def size(self) -> int:
        return sum(size for _, size in self.files)

    @property
    def custom(self) -> bool:
        return self.id.startswith("custom:")

    @property
    def pack(self) -> str:
        """The TinyASR language group; "" for every other model."""
        if not self.id.startswith(tinyasr.PREFIX):
            return ""
        return self.files[0][0].removeprefix("models/").removesuffix(".tzf.gz")

    def folder(self, data_dir: Path) -> Path:
        if self.pack:  # the languages of a group share its files; groups stay apart
            return data_dir / "models" / f"{tinyasr.PREFIX}{self.pack}"
        # The user's own models keep the owner's name, so they never collide.
        if self.custom:  # from the id, so that adding one repository twice stays apart
            name = self.id.removeprefix("custom:").replace("/", "--").replace("#", "--")
        else:
            name = self.repo.split("/")[1]
        return data_dir / "models" / name

    def url(self, name: str) -> str:
        return f"{HUB}/{self.repo}/resolve/{self.revision}/{name}"

    def missing(self, data_dir: Path) -> list[tuple[str, int]]:
        folder = self.folder(data_dir)
        return [(name, size) for name, size in self.files if not (folder / name).is_file()]


def _holo(size: str, revision: str, weights: int, vision: int, ram_gb: int, note: str) -> Model:
    """Holo 3.1 by H Company: a Qwen trained to operate a computer from its screen."""
    name = f"Holo-3.1-{size}"
    return Model(
        f"holo-3.1-{size.split('-')[0].lower()}",
        "llm",
        f"Holo 3.1 {size.split('-')[0]}",
        f"mradermacher/{name}-GGUF",
        revision,
        ((f"{name}.Q4_K_M.gguf", weights), (f"{name}.mmproj-Q8_0.gguf", vision)),
        ram_gb,
        note,
        CONTROL,
    )


CONTROL = "Made for operating a computer"
GENERAL = "General assistants"
SPECIAL = "Small and specialized"
ENGLISH = "English only"
DISTILLED = "Fast distilled"
COMPACT = "Compact (int8, half the memory)"
ANY_LANGUAGE = "Standard Whisper"
ONE_LANGUAGE = "Made for one language"


def _gguf(
    key: str, title: str, repo: str, revision: str, files: tuple, ram_gb: int, note: str,
    group: str = GENERAL,
) -> Model:
    return Model(key, "llm", title, repo, revision, files, ram_gb, note, group)


def _speech(
    key: str, title: str, repo: str, revision: str, files: tuple, ram_gb: int, note: str,
    group: str, language: str = "en",
) -> Model:
    return Model(key, "stt", title, repo, revision, files, ram_gb, note, group, language)


def _vocabulary(model: int, config: int, tokenizer: int, vocabulary: int,
                preprocessor: int = 340) -> tuple:
    files = (("config.json", config), ("model.bin", model))
    if preprocessor:
        files += (("preprocessor_config.json", preprocessor),)
    return (*files, ("tokenizer.json", tokenizer), ("vocabulary.json", vocabulary))


def _qwen(size: str, revision: str, weights: int, vision: int, ram_gb: int, note: str) -> Model:
    return _gguf(
        f"qwen3.5-{size.lower()}", f"Qwen 3.5 {size}", f"unsloth/Qwen3.5-{size}-GGUF", revision,
        ((f"Qwen3.5-{size}-Q4_K_M.gguf", weights), ("mmproj-F16.gguf", vision)), ram_gb, note)


def _gemma(size: str, revision: str, weights: str, bytes_: int, vision: int, ram_gb: int,
           note: str) -> Model:
    return _gguf(
        f"gemma-4-{size.lower()}", f"Gemma 4 {size}", f"unsloth/gemma-4-{size}-it-GGUF", revision,
        ((f"gemma-4-{size}-it-{weights}.gguf", bytes_), ("mmproj-F16.gguf", vision)), ram_gb, note)


def _ministral(size: str, revision: str, weights: int, vision: int, ram_gb: int, note: str) -> Model:
    name = f"Ministral-3-{size}-Instruct-2512"
    return _gguf(
        f"ministral-3-{size.lower()}", f"Ministral 3 {size}", f"unsloth/{name}-GGUF", revision,
        ((f"{name}-Q4_K_M.gguf", weights), ("mmproj-F16.gguf", vision)), ram_gb, note)


MORE = (
    _qwen("0.8B", "6ab461498e2023f6e3c1baea90a8f0fe38ab64d0", 532517120, 204987232, 4,
          "Tiny; sees the screen"),
    _qwen("2B", "f6d5376be1edb4d416d56da11e5397a961aca8ae", 1280835840, 668227264, 6,
          "Light and capable"),
    _qwen("4B", "e87f176479d0855a907a41277aca2f8ee7a09523", 2740937888, 672423616, 8,
          "Strong all-rounder"),
    _qwen("9B", "3885219b6810b007914f3a7950a8d1b469d598a5", 5680522464, 918166080, 16,
          "Very capable on a graphics card"),
    _gguf("qwen3.6-35b", "Qwen 3.6 35B", "unsloth/Qwen3.6-35B-A3B-GGUF",
          "a483e9e6cbd595906af30beda3187c2663a1118c",
          (("Qwen3.6-35B-A3B-UD-Q4_K_M.gguf", 22134528992), ("mmproj-F16.gguf", 899283680)), 32,
          "The most capable here; for powerful computers"),
    _gemma("E2B", "0314792d7f1f7e229411f620751375812bb9faf2", "Q4_K_M", 3106738272, 985654080, 8,
           "Google's small model"),
    _gemma("E4B", "bfc15c382204943c3a8fff0c750b94ae2364d7a3", "Q4_K_M", 4977171584, 990372672, 12,
           "Google's mid-size model"),
    _gemma("12b", "fc034cfff751157913579611efad8462ac1be606", "Q4_K_M", 7121861440, 175115840, 16,
           "Google's large model"),
    _gemma("26B-A4B", "c099eb48e663fd284577b04978a94ffccb261841", "UD-Q4_K_M", 16947541728,
           1193058784, 32, "Google's largest; for powerful computers"),
    _ministral("3B", "7564922f37fa5bbb62b87f09a55c12f1f91d7a6a", 2146497824, 840296608, 8,
               "Mistral's small model; good at tools"),
    _ministral("8B", "3731507ec3e867db16d620f73e14d689125758f4", 5198386720, 857077920, 16,
               "Mistral's mid-size model; good at tools"),
    _gguf("gpt-oss-20b", "gpt-oss 20B", "unsloth/gpt-oss-20b-GGUF",
          "d449b42d93e1c2c7bda5312f5c25c8fb91dfa9b4",
          (("gpt-oss-20b-Q4_K_M.gguf", 11624759488),), 16,
          "OpenAI's open model; strong reasoning, cannot see the screen"),
    _gguf("glm-4.6v-flash", "GLM 4.6V Flash", "unsloth/GLM-4.6V-Flash-GGUF",
          "c78a0727cb5ee489db2f218a212f613943023ee8",
          (("GLM-4.6V-Flash-Q4_K_M.gguf", 6166578784), ("mmproj-F16.gguf", 1786960000)), 16,
          "Reads screens and documents well"),
    _gguf("functiongemma-270m", "FunctionGemma 270M", "unsloth/functiongemma-270m-it-GGUF",
          "1de0f7fc7cae0062012c2e91ef02e642c161aa57",
          (("functiongemma-270m-it-Q4_K_M.gguf", 253127904),), 4,
          "Only calls tools; instant, simple commands only", SPECIAL),
    _gguf("lfm2.5-1.2b", "LFM 2.5 1.2B", "LiquidAI/LFM2.5-1.2B-Instruct-GGUF",
          "8ed288026e23958ad9dfa92d53ed773a8eee7125",
          (("LFM2.5-1.2B-Instruct-Q4_K_M.gguf", 730895168),), 4,
          "Very fast tool calling on a processor", SPECIAL),
    _gguf("lfm2.5-vl-1.6b", "LFM 2.5 VL 1.6B", "LiquidAI/LFM2.5-VL-1.6B-GGUF",
          "36fc16bc95133424921bcc3da009e83b2f23ffb5",
          (("LFM2.5-VL-1.6B-Q4_K_M.gguf", 730896256),
           ("mmproj-LFM2.5-VL-1.6b-Q8_0.gguf", 583109888)), 4,
          "Very fast and sees the screen", SPECIAL),
    _gguf("phi-4-mini", "Phi-4 mini", "unsloth/Phi-4-mini-instruct-GGUF",
          "78eb92a46fc37e6b524df991ed9aca9bc6aa7b80",
          (("Phi-4-mini-instruct-Q4_K_M.gguf", 2491874272),), 8,
          "Good at code and reasoning", SPECIAL),
    _gguf("granite-4-tiny", "Granite 4.0 H Tiny", "unsloth/granite-4.0-h-tiny-GGUF",
          "56b37fdc52891304726c4a0a8b140dd1fc1582d5",
          (("granite-4.0-h-tiny-Q4_K_M.gguf", 4254815392),), 8,
          "IBM's model for tools and business tasks", SPECIAL),
    _speech("whisper-large-v1", "Whisper large-v1", "Systran/faster-whisper-large-v1",
            "b07c8d4be0be90092aa01a29c975077acb8d15c9",
            (("config.json", 2352), ("model.bin", 3086912962), ("tokenizer.json", 2203239),
             ("vocabulary.txt", 459861)), 16, "The first large model", ANY_LANGUAGE),
    _speech("distil-large-v2", "Distil-Whisper large-v2", "Systran/faster-distil-whisper-large-v2",
            "fe9b404fc56de3f7c38606ef9ba6fd83526d05e4",
            _vocabulary(1512556667, 2657, 2481187, 1068103, 339), 8, "Steady and fast", DISTILLED),
    _speech("distil-large-v3.5-int8", "Distil-Whisper large-v3.5 int8",
            "emz-dev/faster-distil-whisper-large-v3.5-int8",
            "7b991f5874cc6e7f5fce5295cb851dff65eca8cc",
            _vocabulary(767556793, 2970, 2480645, 1119981), 6,
            "The newest distilled model, half the size", COMPACT),
    _speech("distil-medium-en-int8", "Distil-Whisper medium English int8",
            "ellisd/faster-whisper-distil-medium-en-int8",
            "b8c0aa202c102b9cfce0cfe9996e7d65c75cebaa",
            _vocabulary(412880403, 2574, 2405678, 825480, 0), 4, "Accurate and light", COMPACT),
    _speech("distil-small-en-int8", "Distil-Whisper small English int8",
            "ellisd/faster-whisper-distil-small-en-int8",
            "25cf541239cf5a11f12481cbbff4972d4c0693d4",
            _vocabulary(170496869, 2668, 2405466, 825480, 0), 4, "Smallest and very fast",
            COMPACT),
    _speech("persian-turbo", "Whisper large-v3-turbo Persian",
            "MohammadBeigi/faster-whisper-large-v3-turbo-persian-int8",
            "a965a9c36c1d65eedc5d51e14dac7bc14042e02e",
            (("config.json", 2263),
             ("model.bin", 814054531),
             ("preprocessor_config.json", 340),
             ("tokenizer.json", 3931381),
             ("vocabulary.json", 1068114)),
            6, "Tuned for Persian", ONE_LANGUAGE, "fa"),
    _speech("arabic-egyptian", "Whisper small Egyptian Arabic",
            "moeshawky/faster-whisper-small-egyptian-arabic",
            "2e9e3b121068c1c6326aabb762b2e89092f62bbc",
            (("config.json", 2348),
             ("model.bin", 483546977),
             ("preprocessor_config.json", 315),
             ("tokenizer.json", 3930494),
             ("vocabulary.json", 1068103)),
            4, "Tuned for Egyptian Arabic", ONE_LANGUAGE, "ar"),
    _speech("turkish-turbo", "Whisper large-v3-turbo Turkish",
            "vincespeed/faster-whisper-large-v3-turbo-turkish",
            "9155d21dbb68f11ca836fb255af870f3f582723b",
            (("config.json", 2487),
             ("model.bin", 1617884929),
             ("preprocessor_config.json", 340),
             ("tokenizer.json", 2710337),
             ("vocabulary.json", 1119981)),
            8, "Tuned for Turkish", ONE_LANGUAGE, "tr"),
    _speech("russian-large", "Whisper large-v3 Russian",
            "bzikst/faster-whisper-large-v3-russian-int8",
            "157ceddec5214ab3f5f710ae8e377058807d2e97",
            (("config.json", 2394),
             ("model.bin", 1551326216),
             ("preprocessor_config.json", 340),
             ("tokenizer.json", 2480617),
             ("vocabulary.json", 1068114)),
            8, "Tuned for Russian", ONE_LANGUAGE, "ru"),
    _speech("chinese-turbo", "Belle Whisper large-v3-turbo Chinese",
            "wolfofbackstreet/faster-whisper-belle-whisper-large-v3-turbo-zh-ct2-int8",
            "ef9ab19499832591c015da632b9848c7edfaea64",
            (("config.json", 2263),
             ("model.bin", 814054531),
             ("preprocessor_config.json", 340),
             ("tokenizer.json", 2710337),
             ("vocabulary.json", 1068114)),
            6, "Tuned for Chinese", ONE_LANGUAGE, "zh"),
    _speech("japanese-kotoba", "Kotoba Whisper v2 Japanese",
            "kotoba-tech/kotoba-whisper-v2.0-faster",
            "f44edd35eaeb2274e85ac7b31fb2c6f59ff1c4bc",
            (("config.json", 2394),
             ("model.bin", 1512927867),
             ("preprocessor_config.json", 340),
             ("tokenizer.json", 2481381),
             ("vocabulary.json", 1068114)),
            8, "Tuned for Japanese", ONE_LANGUAGE, "ja"),
    _speech("korean-turbo", "Whisper large-v3-turbo Korean",
            "ghost613/faster-whisper-large-v3-turbo-korean",
            "24ac9326be16e128adb4c855f5a91cf457deb856",
            (("config.json", 2464),
             ("model.bin", 3235743489),
             ("preprocessor_config.json", 340),
             ("tokenizer.json", 2710337),
             ("vocabulary.json", 1068114)),
            8, "Tuned for Korean", ONE_LANGUAGE, "ko"),
    _speech("french-distil", "Distil-Whisper large-v3 French",
            "brandenkmurray/faster-whisper-large-v3-french-distil-dec16",
            "057779b44e85919e09a2e810f323a505cf7da195",
            (("config.json", 7080),
             ("model.bin", 2247627421),
             ("preprocessor_config.json", 340),
             ("tokenizer.json", 2481353),
             ("vocabulary.json", 1068114)),
            8, "Fast model tuned for French", ONE_LANGUAGE, "fr"),
    _speech("hindi-small", "Whisper small Hindi",
            "collabora/faster-whisper-small-hindi",
            "92e09a8982af971cf2033ed592d4ef8b249baad2",
            (("config.json", 1512),
             ("model.bin", 483546977),
             ("preprocessor_config.json", 339),
             ("tokenizer.json", 2480466),
             ("vocabulary.json", 1068103)),
            4, "Light, tuned for Hindi", ONE_LANGUAGE, "hi"),
    _speech("urdu-large", "Whisper large-v3 Urdu",
            "echovastudio/faster-whisper-large-v3-urdu",
            "809ec44767cc7ff5ee615d754e9a91d8bebbf68f",
            (("config.json", 2394),
             ("model.bin", 3087284237),
             ("preprocessor_config.json", 357),
             ("tokenizer.json", 2480617),
             ("vocabulary.json", 1068114)),
            16, "Tuned for Urdu; large", ONE_LANGUAGE, "ur"),
)


def _speech_group(key: str) -> str:
    if key == "turbo-int8":
        return COMPACT
    if key.startswith("distil"):
        return DISTILLED
    return ENGLISH if key.endswith("-en") else ANY_LANGUAGE


CATALOG = {
    model.id: model
    for model in (
        _holo("0.8B", "a78bdf3064781ab564fcc7e189bd49765809820b", 672330784, 115924352, 4,
              "Made for operating a computer; tiny and fastest"),
        _holo("4B", "72283b3ae666b79a6408dfa69d8b38643dac7fa8", 3066386464, 366895424, 8,
              "Made for operating a computer; fast and accurate"),
        _holo("9B", "ce69b76eaf72ddb71d270ee708d1c094b3dac346", 5629110176, 624230368, 16,
              "Made for operating a computer; most accurate on a graphics card"),
        _holo("35B-A3B", "987c5cc1ebc6c68b5240e19ee7d4d44cd2c3592c", 21166759296, 614195296, 32,
              "Made for operating a computer; for powerful computers"),
        Model(
            "whisper-tiny",
            "stt",
            "Whisper tiny",
            "Systran/faster-whisper-tiny",
            "d90ca5fe260221311c53c58e660288d3deb8d356",
            (
                ("config.json", 2249),
                ("model.bin", 75538270),
                ("tokenizer.json", 2203239),
                ("vocabulary.txt", 459861),
            ),
            4,
            "Tiny and instant; makes many mistakes",
        ),
        Model(
            "whisper-base",
            "stt",
            "Whisper base",
            "Systran/faster-whisper-base",
            "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
            (
                ("config.json", 2309),
                ("model.bin", 145217532),
                ("tokenizer.json", 2203239),
                ("vocabulary.txt", 459861),
            ),
            4,
            "Very light; fair accuracy",
        ),
        Model(
            "whisper-small",
            "stt",
            "Whisper small",
            "Systran/faster-whisper-small",
            "536b0662742c02347bc0e980a01041f333bce120",
            (
                ("config.json", 2370),
                ("model.bin", 483546902),
                ("tokenizer.json", 2203239),
                ("vocabulary.txt", 459861),
            ),
            4,
            "Light and fast",
        ),
        Model(
            "whisper-medium",
            "stt",
            "Whisper medium",
            "Systran/faster-whisper-medium",
            "08e178d48790749d25932bbc082711ddcfdfbc4f",
            (
                ("config.json", 2257),
                ("model.bin", 1527906378),
                ("tokenizer.json", 2203239),
                ("vocabulary.txt", 459861),
            ),
            8,
            "General model",
        ),
        Model(
            "whisper-large-v3",
            "stt",
            "Whisper large-v3",
            "Systran/faster-whisper-large-v3",
            "edaa852ec7e145841d8ffdb056a99866b5f0a478",
            (
                ("config.json", 2394),
                ("model.bin", 3087284237),
                ("preprocessor_config.json", 340),
                ("tokenizer.json", 2480617),
                ("vocabulary.json", 1068114),
            ),
            16,
            "Large general model; slow without an NVIDIA card",
        ),
        Model(
            "whisper-turbo",
            "stt",
            "Whisper large-v3-turbo",
            "deepdml/faster-whisper-large-v3-turbo-ct2",
            "4df90f75321148c3a29a9e2351b7ddf8f5b115a8",
            (
                ("config.json", 2263),
                ("model.bin", 1617884929),
                ("preprocessor_config.json", 340),
                ("tokenizer.json", 2710337),
                ("vocabulary.json", 1068114),
            ),
            8,
            "Accurate and fairly fast",
        ),
        Model(
            "distil-large-v3",
            "stt",
            "Distil-Whisper large-v3",
            "Systran/faster-distil-whisper-large-v3",
            "c3058b475261292e64a0412df1d2681c06260fab",
            (
                ("config.json", 2690),
                ("model.bin", 1512927867),
                ("preprocessor_config.json", 340),
                ("tokenizer.json", 2480617),
                ("vocabulary.json", 1068114),
            ),
            8,
            "Near large-v3 accuracy, much faster",
        ),
        Model(
            "whisper-tiny-en",
            "stt",
            "Whisper tiny English",
            "Systran/faster-whisper-tiny.en",
            "0d3d19a32d3338f10357c0889762bd8d64bbdeba",
            (
                ("config.json", 2317),
                ("model.bin", 75537502),
                ("tokenizer.json", 2128466),
                ("vocabulary.txt", 422309),
            ),
            4,
            "Tiny and quick",
        ),
        Model(
            "whisper-base-en",
            "stt",
            "Whisper base English",
            "Systran/faster-whisper-base.en",
            "3d3d5dee26484f91867d81cb899cfcf72b96be6c",
            (
                ("config.json", 2227),
                ("model.bin", 145216508),
                ("tokenizer.json", 2128466),
                ("vocabulary.txt", 422309),
            ),
            4,
            "Very light",
        ),
        Model(
            "whisper-small-en",
            "stt",
            "Whisper small English",
            "Systran/faster-whisper-small.en",
            "d1d751a5f8271d482d14ca55d9e2deeebbae577f",
            (
                ("config.json", 2657),
                ("model.bin", 483545366),
                ("tokenizer.json", 2128466),
                ("vocabulary.txt", 422309),
            ),
            4,
            "Light and good",
        ),
        Model(
            "whisper-medium-en",
            "stt",
            "Whisper medium English",
            "Systran/faster-whisper-medium.en",
            "a29b04bd15381511a9af671baec01072039215e3",
            (
                ("config.json", 2643),
                ("model.bin", 1527904330),
                ("tokenizer.json", 2128466),
                ("vocabulary.txt", 422309),
            ),
            8,
            "Accurate",
        ),
        Model(
            "whisper-large-v2",
            "stt",
            "Whisper large-v2",
            "Systran/faster-whisper-large-v2",
            "f0fe81560cb8b68660e564f55dd99207059c092e",
            (
                ("config.json", 2796),
                ("model.bin", 3086912962),
                ("tokenizer.json", 2203239),
                ("vocabulary.txt", 459861),
            ),
            16,
            "Large general model; steady on quiet audio",
        ),
        Model(
            "distil-small-en",
            "stt",
            "Distil-Whisper small English",
            "Systran/faster-distil-whisper-small.en",
            "ef77d90526ccd62cde3808ee70626a01e5cf83e4",
            (
                ("config.json", 2812),
                ("model.bin", 332308257),
                ("preprocessor_config.json", 339),
                ("tokenizer.json", 2405466),
                ("vocabulary.json", 825480),
            ),
            4,
            "Very fast",
        ),
        Model(
            "distil-medium-en",
            "stt",
            "Distil-Whisper medium English",
            "Systran/faster-distil-whisper-medium.en",
            "80ddfce281f77766d8943d63109199fc8145dfa5",
            (
                ("config.json", 2574),
                ("model.bin", 788826555),
                ("preprocessor_config.json", 339),
                ("tokenizer.json", 2405678),
                ("vocabulary.json", 825480),
            ),
            8,
            "Fast and accurate",
        ),
        Model(
            "distil-large-v3.5",
            "stt",
            "Distil-Whisper large-v3.5",
            "Purfview/faster-distil-whisper-large-v3.5",
            "d5d2dfb3217791c127b3d86be9ecfc5795c6e307",
            (
                ("config.json", 2690),
                ("model.bin", 1512927867),
                ("preprocessor_config.json", 340),
                ("tokenizer.json", 2480645),
                ("vocabulary.json", 1068114),
            ),
            8,
            "The newest fast model",
        ),
        Model(
            "turbo-int8",
            "stt",
            "Whisper large-v3-turbo int8",
            "Zoont/faster-whisper-large-v3-turbo-int8-ct2",
            "846f74797293e5f605d509a6ab5395a1f2f2874e",
            (
                ("config.json", 2487),
                ("model.bin", 814054531),
                ("preprocessor_config.json", 340),
                ("tokenizer.json", 2710337),
                ("vocabulary.json", 1119981),
            ),
            6,
            "Accurate; half the size of turbo",
        ),
    )
}  # fmt: skip
CATALOG = {
    key: model if model.group else replace(model, group=_speech_group(key))
    for key, model in CATALOG.items()
}
CATALOG.update({model.id: model for model in MORE})
CATALOG.update({
    key: Model(key, "stt", title, tinyasr.REPO, tinyasr.REVISION, files, 4,
               "Very small and very fast on the processor", "TinyASR", language)
    for key, title, _, files, language in tinyasr.entries()
})
BUILT_IN = frozenset(CATALOG)
