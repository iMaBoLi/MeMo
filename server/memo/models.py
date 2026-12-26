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

    def folder(self, data_dir: Path) -> Path:
        return data_dir / "models" / self.repo.split("/")[1]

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


CATALOG = {
    model.id: model
    for model in (
        _llm("qwen3.5-0.8b", "0.8B", "6ab461498e2023f6e3c1baea90a8f0fe38ab64d0",
             532517120, 204987232, 4, "Smallest and fastest; often picks the wrong action"),
        _llm("qwen3.5-2b", "2B", "f6d5376be1edb4d416d56da11e5397a961aca8ae",
             1280835840, 668227264, 6, "Light; fine for simple commands"),
        _llm("qwen3.5-4b", "4B", "e87f176479d0855a907a41277aca2f8ee7a09523",
             2740937888, 672423616, 8, "Balanced accuracy and speed"),
        _llm("qwen3.5-9b", "9B", "3885219b6810b007914f3a7950a8d1b469d598a5",
             5680522464, 918166080, 16, "Most accurate; wants a graphics card"),
        _uncensored("2B", "7f5aee7d2dc4df18bd67eab85ea81e0bc2e98a2c", 1270809024, 668227200, 6),
        _uncensored("4B", "9d3aebb998fcf084086a3d1c60c31035fcfbf8e1", 2707514688, 672423552, 8),
        _uncensored("9B", "419ca34f424adbd9276c09e0271cb6b718e8da1d", 5627045248, 918166016, 16),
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
    )
}  # fmt: skip
