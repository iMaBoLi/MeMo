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


def _llm(id: str, size: str, revision: str, weights: int, vision: int) -> Model:
    return Model(
        id,
        "llm",
        f"Qwen3.5 {size}",
        f"unsloth/Qwen3.5-{size}-GGUF",
        revision,
        ((f"Qwen3.5-{size}-Q4_K_M.gguf", weights), ("mmproj-F16.gguf", vision)),
    )


CATALOG = {
    model.id: model
    for model in (
        _llm("qwen3.5-2b", "2B", "f6d5376be1edb4d416d56da11e5397a961aca8ae",
             1280835840, 668227264),
        _llm("qwen3.5-4b", "4B", "e87f176479d0855a907a41277aca2f8ee7a09523",
             2740937888, 672423616),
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
        ),
    )
}  # fmt: skip
