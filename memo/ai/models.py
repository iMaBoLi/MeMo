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
BUILT_IN = frozenset(CATALOG)
