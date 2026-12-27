import base64

import numpy as np

from memo.voice.audio import BLOCK, Segmenter, to_wav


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


def test_the_sentence_is_offered_while_it_is_spoken():
    segmenter = Segmenter()
    loud = np.full(480, 0.2, dtype="float32")
    offered = []
    for _ in range(100):  # three seconds
        segmenter.add(loud)
        if (so_far := segmenter.live()) is not None:
            offered.append(len(so_far))
    assert len(offered) == 2 and offered[1] > offered[0]


def test_the_speech_library_can_read_a_recording():
    import base64
    import io

    import numpy as np
    from faster_whisper.audio import decode_audio

    from memo.voice.audio import to_wav

    recording = io.BytesIO(base64.b64decode(to_wav(np.zeros(1600, np.float32))))
    assert len(decode_audio(recording)) == 1600
