"""Who is speaking: a voice print for each sentence, and sentences grouped by voice.

The voice print comes from a small speaker model (WeSpeaker ResNet34, ONNX) that runs
on the processor. It is downloaded only when the user asks for it. People talking at
the same moment, or without any pause between them, are not told apart.
"""

from pathlib import Path

import numpy as np

from memo.voice.audio import RATE

MODEL_NAME = "voxceleb_resnet34_LM.onnx"
MODEL_URL = ("https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM/"
             f"resolve/main/{MODEL_NAME}")
MODEL_SHA256 = "7bb2f06e9df17cdf1ef14ee8a15ab08ed28e8d0ef5054ee135741560df2ec068"
SAME_VOICE = 0.4  # cosine similarity above which two groups are one person
SHORTEST = RATE  # less than a second is too little to recognize a voice by
FRAME, SHIFT, FFT, BANDS = 400, 160, 512, 80


def model_path(data_dir: Path) -> Path:
    return data_dir / "models" / "speaker" / MODEL_NAME


def _mel_banks() -> np.ndarray:
    def mel(hertz):
        return 1127.0 * np.log(1.0 + hertz / 700.0)

    edges = np.linspace(mel(20.0), mel(RATE / 2), BANDS + 2)
    bins = mel(np.arange(FFT // 2 + 1) * RATE / FFT)
    left, middle, right = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    rising, falling = (bins - left) / (middle - left), (right - bins) / (right - middle)
    return np.maximum(0.0, np.minimum(rising, falling)).astype(np.float32)


def features(samples: np.ndarray) -> np.ndarray:
    """Log mel energies as Kaldi computes them, with the mean of each band removed."""
    samples = np.asarray(samples, dtype=np.float32) * 32768
    count = 1 + (len(samples) - FRAME) // SHIFT
    frames = np.lib.stride_tricks.sliding_window_view(samples, FRAME)[::SHIFT][:count].copy()
    frames -= frames.mean(axis=1, keepdims=True)
    frames[:, 1:] -= 0.97 * frames[:, :-1]
    frames[:, 0] *= 0.03
    power = np.abs(np.fft.rfft(frames * np.hamming(FRAME).astype(np.float32), FFT)) ** 2
    found = np.log(np.maximum(power.astype(np.float32) @ _mel_banks().T, 1.1921e-7))
    return found - found.mean(axis=0, keepdims=True)


class Embedder:
    def __init__(self, path: Path) -> None:
        import onnxruntime

        self._session = onnxruntime.InferenceSession(str(path), providers=["CPUExecutionProvider"])

    def __call__(self, samples: np.ndarray) -> np.ndarray | None:
        """A unit vector for the voice, or None when there is too little of it."""
        if len(samples) < SHORTEST:
            return None
        name = self._session.get_inputs()[0].name
        found = self._session.run(None, {name: features(samples)[None]})[0][0]
        return found / (np.linalg.norm(found) or 1.0)


def cluster(prints: list, threshold: float = SAME_VOICE) -> list[int]:
    """A speaker number (from 1, in order of first speaking) for each voice print.

    Groups whose voices are most alike are joined first. A sentence with no print
    (too short) gets the speaker of the sentence before it.
    """
    known = [i for i, one in enumerate(prints) if one is not None]
    groups = [[i] for i in known]
    if len(groups) > 1:
        vectors = np.stack([prints[i] for i in known])
        alike = vectors @ vectors.T  # average similarity between groups, updated as they join
        np.fill_diagonal(alike, -np.inf)
        sizes = np.ones(len(groups))
        while True:
            a, b = divmod(int(np.argmax(alike)), len(groups))
            if alike[a, b] < threshold:
                break
            a, b = min(a, b), max(a, b)
            joined = (alike[a] * sizes[a] + alike[b] * sizes[b]) / (sizes[a] + sizes[b])
            alike[a, :], alike[:, a] = joined, joined
            alike[a, a] = -np.inf
            alike[b, :], alike[:, b] = -np.inf, -np.inf
            sizes[a] += sizes[b]
            groups[a] += groups[b]
            groups[b] = []
    owner = {i: number for number, group in enumerate(groups) for i in group}
    numbers: dict[int, int] = {}
    found, last = [], 1
    for i in range(len(prints)):
        if i in owner:
            last = numbers.setdefault(owner[i], len(numbers) + 1)
        found.append(last)
    return found
