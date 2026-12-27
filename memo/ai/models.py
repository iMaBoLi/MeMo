"""The local models MeMo can download, pinned to exact versions."""

from dataclasses import dataclass
from pathlib import Path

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
    languages: tuple[str, ...] = ()  # what a speech model understands; () means many

    @property
    def size(self) -> int:
        return sum(size for _, size in self.files)

    @property
    def custom(self) -> bool:
        return self.id.startswith("custom:")

    def folder(self, data_dir: Path) -> Path:
        # The user's own models keep the owner's name, so they never collide.
        name = self.repo.replace("/", "--") if self.custom else self.repo.split("/")[1]
        return data_dir / "models" / name

    def url(self, name: str) -> str:
        return f"{HUB}/{self.repo}/resolve/{self.revision}/{name}"

    def missing(self, data_dir: Path) -> list[tuple[str, int]]:
        folder = self.folder(data_dir)
        return [(name, size) for name, size in self.files if not (folder / name).is_file()]


def _llm(
    id: str, size: str, revision: str, weights: int, vision: int, ram_gb: int, note: str
) -> Model:
    return Model(
        id,
        "llm",
        f"Qwen3.5 {size}",
        f"unsloth/Qwen3.5-{size}-GGUF",
        revision,
        ((f"Qwen3.5-{size}-Q4_K_M.gguf", weights), ("mmproj-F16.gguf", vision)),
        ram_gb,
        note,
    )


def _uncensored(size: str, revision: str, weights: int, vision: int, ram_gb: int) -> Model:
    """A Qwen3.5 with its refusals removed ("abliterated" by huihui-ai).

    Never recommended automatically; MeMo's own confirmations apply to it unchanged.
    """
    name = f"Huihui-Qwen3.5-{size}-abliterated"
    return Model(
        f"qwen3.5-{size.lower()}-uncensored",
        "llm",
        f"Qwen3.5 {size} Uncensored",
        f"mradermacher/{name}-GGUF",
        revision,
        ((f"{name}.Q4_K_M.gguf", weights), (f"{name}.mmproj-f16.gguf", vision)),
        ram_gb,
        "Does not refuse requests; risky actions still ask you first",
    )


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
    )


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
        _llm("qwen3.5-0.8b", "0.8B", "6ab461498e2023f6e3c1baea90a8f0fe38ab64d0",
             532517120, 204987232, 4, "Smallest and fastest; often picks the wrong action"),
        _llm("qwen3.5-2b", "2B", "f6d5376be1edb4d416d56da11e5397a961aca8ae",
             1280835840, 668227264, 6, "Light; fine for simple commands"),
        _llm("qwen3.5-4b", "4B", "e87f176479d0855a907a41277aca2f8ee7a09523",
             2740937888, 672423616, 8, "Balanced accuracy and speed"),
        _llm("qwen3.5-9b", "9B", "3885219b6810b007914f3a7950a8d1b469d598a5",
             5680522464, 918166080, 16, "Most accurate; wants a graphics card"),
        _llm("qwen3.5-27b", "27B", "3221f178a6b842d04f1fb42f1c413534adcc0a6a",
             16740812704, 927607040, 32, "Very accurate; wants 24 GB of graphics memory"),
        _llm("qwen3.5-35b", "35B-A3B", "bc014a17be43adabd7066b7a86075ff935c6a4e2",
             22016023168, 899283648, 32, "Largest; for powerful computers"),
        _uncensored("2B", "7f5aee7d2dc4df18bd67eab85ea81e0bc2e98a2c", 1270809024, 668227200, 6),
        _uncensored("4B", "9d3aebb998fcf084086a3d1c60c31035fcfbf8e1", 2707514688, 672423552, 8),
        _uncensored("9B", "419ca34f424adbd9276c09e0271cb6b718e8da1d", 5627045248, 918166016, 16),
        Model(
            "gemma-4-e2b",
            "llm",
            "Gemma 4 E2B",
            "unsloth/gemma-4-E2B-it-GGUF",
            "0314792d7f1f7e229411f620751375812bb9faf2",
            (("gemma-4-E2B-it-Q4_K_M.gguf", 3106738272), ("mmproj-F16.gguf", 985654080)),
            8,
            "Google's small model; quick and capable",
        ),
        Model(
            "gemma-4-e4b",
            "llm",
            "Gemma 4 E4B",
            "unsloth/gemma-4-E4B-it-GGUF",
            "bfc15c382204943c3a8fff0c750b94ae2364d7a3",
            (("gemma-4-E4B-it-Q4_K_M.gguf", 4977171584), ("mmproj-F16.gguf", 990372672)),
            8,
            "Good all-rounder with strong vision",
        ),
        Model(
            "gemma-4-26b",
            "llm",
            "Gemma 4 26B-A4B",
            "unsloth/gemma-4-26B-A4B-it-GGUF",
            "c099eb48e663fd284577b04978a94ffccb261841",
            (("gemma-4-26B-A4B-it-UD-Q4_K_M.gguf", 16947541728), ("mmproj-F16.gguf", 1193058784)),
            32,
            "Very capable and quick for its size",
        ),
        Model(
            "gemma-4-31b",
            "llm",
            "Gemma 4 31B",
            "unsloth/gemma-4-31B-it-GGUF",
            "c1ac76e99d5513b141e8adde7288b85c3f9c32ec",
            (("gemma-4-31B-it-Q4_K_M.gguf", 18323733440), ("mmproj-F16.gguf", 1198957024)),
            32,
            "Google's strongest; wants a large graphics card",
        ),
        Model(
            "qwen3.6-27b",
            "llm",
            "Qwen3.6 27B",
            "unsloth/Qwen3.6-27B-GGUF",
            "82d411acf4a06cfb8d9b073a5211bf410bfc29bf",
            (("Qwen3.6-27B-Q4_K_M.gguf", 16817244384), ("mmproj-F16.gguf", 927607360)),
            32,
            "Excellent at multi-step work on the screen",
        ),
        Model(
            "qwen3.6-35b",
            "llm",
            "Qwen3.6 35B-A3B",
            "unsloth/Qwen3.6-35B-A3B-GGUF",
            "a483e9e6cbd595906af30beda3187c2663a1118c",
            (("Qwen3.6-35B-A3B-UD-Q4_K_M.gguf", 22134528992), ("mmproj-F16.gguf", 899283680)),
            32,
            "Newest large Qwen; strong at multi-step work",
        ),
        Model(
            "ministral-3-3b",
            "llm",
            "Ministral 3 3B",
            "unsloth/Ministral-3-3B-Instruct-2512-GGUF",
            "7564922f37fa5bbb62b87f09a55c12f1f91d7a6a",
            (("Ministral-3-3B-Instruct-2512-Q4_K_M.gguf", 2146497824), ("mmproj-F16.gguf", 840296608)),  # noqa: E501
            8,
            "Light, with reliable tool use",
        ),
        Model(
            "ministral-3-8b",
            "llm",
            "Ministral 3 8B",
            "unsloth/Ministral-3-8B-Instruct-2512-GGUF",
            "3731507ec3e867db16d620f73e14d689125758f4",
            (("Ministral-3-8B-Instruct-2512-Q4_K_M.gguf", 5198386720), ("mmproj-F16.gguf", 857077920)),  # noqa: E501
            16,
            "Balanced, with reliable tool use",
        ),
        Model(
            "ministral-3-14b",
            "llm",
            "Ministral 3 14B",
            "unsloth/Ministral-3-14B-Instruct-2512-GGUF",
            "9b948841b705cc11285ff274b84ba6c885908b19",
            (("Ministral-3-14B-Instruct-2512-Q4_K_M.gguf", 8239067840), ("mmproj-F16.gguf", 878053536)),  # noqa: E501
            16,
            "Accurate mid-size model",
        ),
        Model(
            "mistral-small-3.2",
            "llm",
            "Mistral Small 3.2 24B",
            "unsloth/Mistral-Small-3.2-24B-Instruct-2506-GGUF",
            "b750ec2299225e492f1bd27cab88a0a595fa848f",
            (("Mistral-Small-3.2-24B-Instruct-2506-Q4_K_M.gguf", 14333922848), ("mmproj-F16.gguf", 878053568)),  # noqa: E501
            32,
            "Accurate and dependable",
        ),
        Model(
            "glm-4.6v-flash",
            "llm",
            "GLM-4.6V Flash",
            "unsloth/GLM-4.6V-Flash-GGUF",
            "c78a0727cb5ee489db2f218a212f613943023ee8",
            (("GLM-4.6V-Flash-Q4_K_M.gguf", 6166578784), ("mmproj-F16.gguf", 1786960000)),
            16,
            "Built to read screens and use tools",
        ),
        Model(
            "persian-turbo",
            "stt",
            "Whisper large-v3-turbo Persian",
            "MohammadBeigi/faster-whisper-large-v3-turbo-persian-int8",
            "a965a9c36c1d65eedc5d51e14dac7bc14042e02e",
            (
                ("config.json", 2263),
                ("model.bin", 814054531),
                ("preprocessor_config.json", 340),
                ("tokenizer.json", 3931381),
                ("vocabulary.json", 1068114),
            ),
            6,
            "Tuned for Persian",
            ("Persian",),
        ),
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
            "Very light; fair in English",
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
            "Light and fast; weaker in Persian",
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
            "General model, many languages",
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
            "Accurate in many languages and fairly fast",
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
            "English only; near large-v3 accuracy, much faster",
            ("English",),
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
            "Tiny, English only",
            ("English",),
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
            "Very light, English only",
            ("English",),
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
            "Light and good in English",
            ("English",),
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
            "Accurate English",
            ("English",),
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
            "Very fast English",
            ("English",),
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
            "Fast, accurate English",
            ("English",),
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
            "The newest fast English model",
            ("English",),
        ),
        Model(
            "turkish-turbo",
            "stt",
            "Whisper large-v3-turbo Turkish",
            "vincespeed/faster-whisper-large-v3-turbo-turkish",
            "9155d21dbb68f11ca836fb255af870f3f582723b",
            (
                ("config.json", 2487),
                ("model.bin", 1617884929),
                ("preprocessor_config.json", 340),
                ("tokenizer.json", 2710337),
                ("vocabulary.json", 1119981),
            ),
            8,
            "Tuned for Turkish",
            ("Turkish",),
        ),
        Model(
            "japanese-kotoba",
            "stt",
            "Kotoba Whisper v2 Japanese",
            "kotoba-tech/kotoba-whisper-v2.0-faster",
            "f44edd35eaeb2274e85ac7b31fb2c6f59ff1c4bc",
            (
                ("config.json", 2394),
                ("model.bin", 1512927867),
                ("preprocessor_config.json", 340),
                ("tokenizer.json", 2481381),
                ("vocabulary.json", 1068114),
            ),
            8,
            "Tuned for Japanese",
            ("Japanese",),
        ),
        Model(
            "arabic-egyptian",
            "stt",
            "Whisper small Egyptian Arabic",
            "moeshawky/faster-whisper-small-egyptian-arabic",
            "2e9e3b121068c1c6326aabb762b2e89092f62bbc",
            (
                ("config.json", 2348),
                ("model.bin", 483546977),
                ("preprocessor_config.json", 315),
                ("tokenizer.json", 3930494),
                ("vocabulary.json", 1068103),
            ),
            4,
            "Tuned for Egyptian Arabic",
            ("Arabic",),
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
            "Accurate in many languages; half the size of turbo",
        ),
        Model(
            "russian-large",
            "stt",
            "Whisper large-v3 Russian",
            "bzikst/faster-whisper-large-v3-russian-int8",
            "157ceddec5214ab3f5f710ae8e377058807d2e97",
            (
                ("config.json", 2394),
                ("model.bin", 1551326216),
                ("preprocessor_config.json", 340),
                ("tokenizer.json", 2480617),
                ("vocabulary.json", 1068114),
            ),
            8,
            "Tuned for Russian",
            ("Russian",),
        ),
        Model(
            "chinese-turbo",
            "stt",
            "Belle Whisper large-v3-turbo Chinese",
            "wolfofbackstreet/faster-whisper-belle-whisper-large-v3-turbo-zh-ct2-int8",
            "ef9ab19499832591c015da632b9848c7edfaea64",
            (
                ("config.json", 2263),
                ("model.bin", 814054531),
                ("preprocessor_config.json", 340),
                ("tokenizer.json", 2710337),
                ("vocabulary.json", 1068114),
            ),
            6,
            "Tuned for Chinese",
            ("Chinese",),
        ),
        Model(
            "korean-turbo",
            "stt",
            "Whisper large-v3-turbo Korean",
            "ghost613/faster-whisper-large-v3-turbo-korean",
            "24ac9326be16e128adb4c855f5a91cf457deb856",
            (
                ("config.json", 2464),
                ("model.bin", 3235743489),
                ("preprocessor_config.json", 340),
                ("tokenizer.json", 2710337),
                ("vocabulary.json", 1068114),
            ),
            8,
            "Tuned for Korean",
            ("Korean",),
        ),
        Model(
            "french-distil",
            "stt",
            "Distil-Whisper large-v3 French",
            "brandenkmurray/faster-whisper-large-v3-french-distil-dec16",
            "057779b44e85919e09a2e810f323a505cf7da195",
            (
                ("config.json", 7080),
                ("model.bin", 2247627421),
                ("preprocessor_config.json", 340),
                ("tokenizer.json", 2481353),
                ("vocabulary.json", 1068114),
            ),
            8,
            "Fast model tuned for French",
            ("French",),
        ),
        Model(
            "hindi-small",
            "stt",
            "Whisper small Hindi",
            "collabora/faster-whisper-small-hindi",
            "92e09a8982af971cf2033ed592d4ef8b249baad2",
            (
                ("config.json", 1512),
                ("model.bin", 483546977),
                ("preprocessor_config.json", 339),
                ("tokenizer.json", 2480466),
                ("vocabulary.json", 1068103),
            ),
            4,
            "Light, tuned for Hindi",
            ("Hindi",),
        ),
        Model(
            "urdu-large",
            "stt",
            "Whisper large-v3 Urdu",
            "echovastudio/faster-whisper-large-v3-urdu",
            "809ec44767cc7ff5ee615d754e9a91d8bebbf68f",
            (
                ("config.json", 2394),
                ("model.bin", 3087284237),
                ("preprocessor_config.json", 357),
                ("tokenizer.json", 2480617),
                ("vocabulary.json", 1068114),
            ),
            16,
            "Tuned for Urdu; large",
            ("Urdu",),
        ),
    )
}  # fmt: skip
BUILT_IN = frozenset(CATALOG)
