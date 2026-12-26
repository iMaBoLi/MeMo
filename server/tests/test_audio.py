import base64

import numpy as np

from memo.audio import BLOCK, Segmenter, to_wav


def feed(segmenter, level, count):
    block = np.full(BLOCK, level, dtype="float32")
    return [result for _ in range(count) if (result := segmenter.add(block)) is not None]


def test_a_sentence_ends_after_silence():
    segmenter = Segmenter()
    assert not feed(segmenter, 0.001, 50)
    assert not feed(segmenter, 0.2, 40)
    sentences = feed(segmenter, 0.001, 40)
    assert len(sentences) == 1
    assert 1.5 < len(sentences[0]) / 16000 < 2.5


def test_a_click_is_ignored():
    segmenter = Segmenter()
    feed(segmenter, 0.2, 3)
    assert not feed(segmenter, 0.001, 40)


def test_wav_is_what_the_recogniser_expects():
    assert base64.b64decode(to_wav(np.zeros(160))).startswith(b"RIFF")
