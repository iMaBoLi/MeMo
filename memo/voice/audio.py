"""The computer's microphone, cut into one WAV recording per spoken sentence."""

import base64
import io
import wave
from collections import deque
from collections.abc import Callable

import numpy as np

RATE = 16000
BLOCK = 480  # 30 ms
SILENCE_SECONDS = 0.5
DRAFT_SECONDS = 0.2  # a pause this long: start recognizing while waiting for the rest of it
MIN_SPEECH_SECONDS = 0.25
MAX_SECONDS = 20
MAX_HELD_SECONDS = 60  # one press of the push-to-talk key
PRE_ROLL_BLOCKS = 10  # keeps the start of the first word
MIN_LEVEL = 0.012
KEEP_GOING = 0.6  # once speaking, softer sounds still belong to the sentence
LIVE_SECONDS = 1.2  # how much new speech before the live text is refreshed


class Segmenter:
    """Energy-based sentence detection that adapts to the room's noise."""

    def __init__(self, min_level: float = MIN_LEVEL, silence: float = SILENCE_SECONDS) -> None:
        self.min_level = min_level  # quieter sound is never speech
        self.silence = silence  # this long a pause ends a sentence
        self.boost = 1.0  # raised while MeMo itself is talking
        self.level = 0.0
        self._noise = 0.004
        self.reset()

    def reset(self) -> None:
        self._blocks: deque[np.ndarray] = deque()
        self._speech = 0.0
        self._silence = 0.0
        self._shown = 0.0
        self._draft: np.ndarray | None = None  # the sentence, if the pause goes on
        self._draft_taken = False

    def take_draft(self) -> np.ndarray | None:
        """The sentence as it will be if nothing more is said; given once per pause."""
        if self._draft is None or self._draft_taken:
            return None
        self._draft_taken = True
        return self._draft

    @property
    def speech(self) -> float:
        """Seconds of speech in the sentence being heard."""
        return self._speech

    def live(self) -> np.ndarray | None:
        """The sentence so far, each time enough new speech has arrived."""
        if self._silence or self._speech - self._shown < LIVE_SECONDS:
            return None
        self._shown = self._speech
        return np.concatenate(self._blocks)

    def add(self, block: np.ndarray) -> np.ndarray | None:
        """Take one block of samples; return a whole sentence when it has ended."""
        seconds = len(block) / RATE
        self.level = float(np.sqrt(np.mean(np.square(block))))
        self._blocks.append(block)
        threshold = max(self.min_level, self._noise * 3) * self.boost
        if self._speech:  # word endings are softer than word beginnings
            threshold *= KEEP_GOING
        if self.level > threshold:
            self._speech += seconds
            self._silence = 0.0
            self._draft = None  # the pause was only between two words
        elif self._speech:
            self._silence += seconds
        else:
            self._noise = 0.95 * self._noise + 0.05 * self.level
            while len(self._blocks) > PRE_ROLL_BLOCKS:
                self._blocks.popleft()
            return None
        total = sum(len(item) for item in self._blocks) / RATE
        if self._draft is None and self._silence >= DRAFT_SECONDS and self._speech >= MIN_SPEECH_SECONDS:
            self._draft, self._draft_taken = np.concatenate(self._blocks), False
        if self._silence < self.silence and total < MAX_SECONDS:
            return None
        sentence = None
        if self._speech >= MIN_SPEECH_SECONDS:
            # The draft holds every spoken sample, and it may already be recognized.
            sentence = self._draft if self._draft is not None else np.concatenate(self._blocks)
        self.reset()
        return sentence


def to_wav(samples: np.ndarray) -> str:
    """Encode samples in -1..1 as a base64 16-bit mono WAV."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return base64.b64encode(buffer.getvalue()).decode()


def chime() -> None:
    """A short two-note sound: the assistant heard its name."""
    import sounddevice

    times = np.linspace(0, 0.09, int(RATE * 0.09), endpoint=False)
    fade = np.sin(np.pi * times / times[-1])
    notes = [0.2 * fade * np.sin(2 * np.pi * pitch * times) for pitch in (660, 990)]
    sounddevice.play(np.concatenate(notes).astype("float32"), RATE)


def input_devices() -> list[tuple[int, str]]:
    import sounddevice

    return [
        (index, device["name"])
        for index, device in enumerate(sounddevice.query_devices())
        if device["max_input_channels"] > 0
    ]


class Microphone:
    """Listen on the default input device and report each sentence as a WAV."""

    def __init__(
        self,
        on_sentence: Callable[[str], None],
        segmenter: Segmenter,
        on_partial: Callable[[str], None] | None = None,
    ) -> None:
        self._on_sentence = on_sentence
        self._on_partial = on_partial
        self.live = True  # report a sentence while it is still being spoken
        self.segmenter = self._segmenter = segmenter
        self.device = ""  # part of a device name; empty means the system default
        self.on_block: Callable[[Segmenter], None] | None = None
        self.on_draft: Callable[[str], None] | None = None  # a sentence that seems over
        self._stream = None
        self._held: list[np.ndarray] | None = None  # filled while the talk key is down
        self._opened_to_hold = False

    def press(self) -> None:
        """Start taking everything said, until release; works with listening off too."""
        if self._held is not None:
            return
        self._held = []
        self._opened_to_hold = not self._stream
        try:
            self.start()
        except Exception:
            self._held = None
            raise

    def release(self) -> str | None:
        """What was said while the key was down, as a WAV."""
        held, self._held = self._held, None
        if self._opened_to_hold:
            self.stop()
            self._opened_to_hold = False
        self._segmenter.reset()
        if not held or sum(map(len, held)) < MIN_SPEECH_SECONDS * RATE:
            return None
        return to_wav(np.concatenate(held))

    @property
    def level(self) -> float:
        return self._segmenter.level if self._stream else 0.0

    def start(self) -> None:
        if self._stream:
            return
        import sounddevice  # loads PortAudio, so only when the microphone is used

        def callback(data: np.ndarray, *_: object) -> None:
            if (held := self._held) is not None:
                self._segmenter.level = float(np.sqrt(np.mean(np.square(data))))
                if len(held) < MAX_HELD_SECONDS * RATE // BLOCK:
                    held.append(data[:, 0].copy())
                return
            sentence = self._segmenter.add(data[:, 0].copy())
            if self.on_block:
                self.on_block(self._segmenter)
            if sentence is not None:
                self._on_sentence(to_wav(sentence))
            elif self.on_draft and (draft := self._segmenter.take_draft()) is not None:
                self.on_draft(to_wav(draft))
            elif self.live and self._on_partial:
                if (so_far := self._segmenter.live()) is not None:
                    self._on_partial(to_wav(so_far))

        options = dict(
            samplerate=RATE, channels=1, dtype="float32", blocksize=BLOCK, callback=callback
        )
        device = next((i for i, name in input_devices() if name == self.device), None)
        stream = sounddevice.InputStream(device=device, **options)
        stream.start()
        self._stream = stream

    def stop(self) -> None:
        if self._stream:
            self._stream.close()
            self._stream = None
        self._segmenter.reset()
