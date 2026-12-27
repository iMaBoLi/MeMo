"""Telling the speakers of a meeting apart. The model itself is replaced by a stand-in."""

import asyncio
import wave

import numpy as np

from memo.controller import Controller
from memo.features import meeting
from memo.voice import speakers
from memo.voice.audio import RATE


def test_voices_are_grouped_in_order_of_first_speaking():
    a, b = np.array([1.0, 0.0]), np.array([0.0, 1.0])
    assert speakers.cluster([b, a, None, b, a]) == [1, 2, 2, 1, 2]
    assert speakers.cluster([None]) == [1]
    assert speakers.cluster([]) == []


def test_features_have_eighty_bands():
    sound = np.random.default_rng(1).standard_normal(RATE).astype(np.float32) * 0.1
    found = speakers.features(sound)
    assert found.shape == (98, 80) and abs(float(found.mean())) < 1e-3


def test_a_transcript_names_its_speakers(tmp_path, monkeypatch):
    # Two "voices": a low and a high tone, each followed by a pause.
    def tone(pitch):
        times = np.arange(RATE * 2) / RATE
        sound = (0.3 * np.sin(2 * np.pi * pitch * times) * 32767).astype("<i2")
        return sound.tobytes() + bytes(RATE * 2)

    path = tmp_path / "m.wav"
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(tone(200) + tone(2000) + tone(200))

    def stand_in(samples):
        crossings = np.count_nonzero(np.diff(np.signbit(samples)))
        return np.array([1.0, 0.0]) if crossings < 2000 else np.array([0.0, 1.0])

    app = Controller()
    feature = app._hub.features["meetings"]
    monkeypatch.setattr(feature, "embedder", lambda: stand_in)
    key = feature.add("two", path)

    async def transcribe(piece, language):
        return "hello"

    async def complete(system, text):
        return "summary"

    asyncio.run(feature.process(key, transcribe, complete, "English"))
    lines = app.feature("meetings", "show", {"id": key})["output"].splitlines()
    assert [line.split("] ")[1] for line in lines] == [
        "Speaker 1: hello", "Speaker 2: hello", "Speaker 1: hello"]
    assert app.feature("meetings", "rename", {"id": key, "number": "1", "name": "Ali"})["ok"]
    assert "Ali: hello" in app.feature("meetings", "show", {"id": key})["output"]
    assert len(list(meeting.sentences(path))) == 3
