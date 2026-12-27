"""Live voice conversation: talk without the name, hear the answer, cut in at any time.

Speech is recognized and the answer is spoken on this computer (the online engine is
used only when the user chose it for the whole assistant). The answer is spoken
sentence by sentence while the model is still writing it, and everything stays in
the same conversation as typed commands.
"""

import logging
import queue
import re
import threading
import time
from collections import deque

from memo.features.base import Feature, FeatureError, button, buttons, field, form, note
from memo.features.knowledge import normalize
from memo.system import tts
from memo.tools.base import Args, Risk, Tool, obj

log = logging.getLogger(__name__)

INTERRUPT_SECONDS = 0.35  # this much speech while MeMo talks silences it
ECHO_BOOST = 2.5  # how much louder than usual counts as speech while MeMo talks
ECHO_SECONDS = 4.0  # for this long after talking, its own words may still be heard
HOLD_SECONDS = 2.5  # how long an unfinished sentence waits for the rest
PAUSE = 0.5  # seconds of silence that end a turn
LONGEST_PIECE = 240
END = ("پایان گفتگو", "پایان گفت و گو", "تمام کن گفتگو", "stop conversation", "end conversation",
       "goodbye memo")
# A sentence that ends in one of these is not finished yet.
UNFINISHED = {"and", "or", "but", "so", "because", "then", "the", "with", "to",
              "و", "که", "ولی", "اما", "چون", "یا", "تا", "بعد", "سپس", "از", "به"}
_END_OF_SENTENCE = re.compile(r"(?<=[.!?؟…])\s+|\n+|(?<=[.!?؟…])$")


def words_of(text: str) -> list[str]:
    return re.findall(r"\w+", normalize(text.replace("\u200c", " ")))


def split_ready(buffer: str) -> tuple[list[str], str]:
    """The finished sentences at the start of a text still being written, and the rest."""
    ready = []
    while True:
        found = _END_OF_SENTENCE.search(buffer)
        # A full stop at the very end may be a decimal point: wait for what follows.
        if found and found.end() < len(buffer):
            ready.append(buffer[: found.start()].strip())
            buffer = buffer[found.end():]
        elif len(buffer) > LONGEST_PIECE and " " in buffer:
            cut = buffer.rfind(" ", 0, LONGEST_PIECE)
            cut = cut if cut > 0 else buffer.find(" ")
            ready.append(buffer[:cut])
            buffer = buffer[cut + 1:]
        else:
            return [one for one in ready if one], buffer


def clean(text: str) -> str:
    """Without the marks a voice would read out."""
    return re.sub(r"```.*?```|https?://\S+|[*_#`>|]", " ", text, flags=re.DOTALL).strip()


class VoiceChat(Feature):
    id = "voicechat"
    title = "Live voice conversation"
    summary = "Talk back and forth, and cut in whenever you like"
    group = "Agent"
    live = True

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.on = False
        self.speaker = tts.Speaker()
        self._queue: queue.Queue[tuple[int, str]] = queue.Queue()
        self._turn = 0  # pieces of an older turn are not spoken
        self._buffer = ""
        self._streamed = ""
        self._said: deque[tuple[float, str]] = deque(maxlen=20)
        self._silent_since = 0.0
        self._held: tuple[float, str] = (0.0, "")
        self._worker: threading.Thread | None = None

    def data(self):
        return self.store({}, "voicechat")

    def choices(self) -> tuple[str, int]:
        saved = self.data().load()
        return str(saved.get("voice", "")), int(saved.get("speed", 0))

    # Turning it on and off.

    def start(self) -> None:
        if not tts.available():
            raise FeatureError(tts.NO_VOICE)
        controller = self.hub.controller
        if not controller._assistant:
            raise FeatureError("MeMo is not ready yet.")
        self.on = True
        if not self._worker:
            self._worker = threading.Thread(target=self._talk, daemon=True)
            self._worker.start()
        controller.listen(True)
        controller.voice_mode(self)

    def stop(self) -> None:
        if not self.on:
            return
        self.on = False
        self.interrupt()
        self._held = (0.0, "")
        self.hub.controller.voice_mode(None)

    def close(self) -> None:
        self.on = False
        self.interrupt()

    def interrupt(self) -> None:
        """Silence, and forget what was waiting to be spoken."""
        self._turn += 1
        self._buffer = ""
        self.speaker.stop()

    @property
    def talking(self) -> bool:
        return self.speaker.playing or not self._queue.empty()

    # What the microphone and the assistant tell us.

    def voice_heard(self, seconds: float) -> None:
        """Called by the microphone while the user is speaking."""
        if self.on and self.speaker.playing and seconds >= INTERRUPT_SECONDS:
            self.interrupt()

    def accept(self, text: str) -> str:
        """What of a heard sentence is meant for the assistant; "" for none of it."""
        if not self.on:
            return text
        words = words_of(text)
        if not words or self._is_echo(words):
            return ""
        joined = " ".join(words)
        if any(joined == " ".join(words_of(end)) for end in END):
            self.stop()
            return ""
        at, held = self._held
        if held:
            text = f"{held} {text}"
            self._held = (0.0, "")
        if words[-1] in UNFINISHED and len(words) > 1:
            self._held = (time.monotonic(), text.rstrip(" .،,"))
            return ""
        return text

    def _is_echo(self, words: list[str]) -> bool:
        """MeMo's own voice coming back through the microphone."""
        now = time.monotonic()
        if not self.talking and now - self._silent_since > ECHO_SECONDS:
            return False
        recent = [word for at, text in self._said if now - at < 60 for word in words_of(text)]
        said = f" {' '.join(recent)} "
        if len(words) < 3:
            return f" {' '.join(words)} " in said
        return sum(f" {word} " in said for word in words) / len(words) >= 0.8

    def heard_text(self, piece: str) -> None:
        """A piece of the answer while the model is still writing it."""
        if not self.on:
            return
        self._streamed += piece
        ready, self._buffer = split_ready(self._buffer + piece)
        for sentence in ready:
            self.say(sentence)

    def say(self, text: str) -> None:
        if self.on and (text := clean(text)):
            self._queue.put((self._turn, text))

    def observe(self, kind, data) -> None:
        if not self.on:
            return
        if kind == "transcript":
            self.interrupt()
            self._streamed = ""
        elif kind == "reply":
            rest, self._buffer = self._buffer, ""
            text = str(data.get("text", ""))
            if self._streamed.strip().endswith(text.strip()) and text.strip():
                self.say(rest)
            else:  # an answer that was not streamed, such as an instant command
                self.say(text)
            self._streamed = ""
        elif kind in ("error", "done"):
            self.say(str(data.get("text", "")))
        elif kind == "confirm":
            persian = self.hub.controller.poll_language() == "Persian"
            self.say("برای این کار تأیید شما لازم است." if persian
                     else "This needs your approval.")
        elif kind == "stopped":
            self.interrupt()

    def tick(self) -> None:
        at, held = self._held
        if held and time.monotonic() - at > HOLD_SECONDS:
            self._held = (0.0, "")
            self.hub.controller.command(held)  # it was the whole sentence after all

    def _talk(self) -> None:
        while True:
            turn, text = self._queue.get()
            if turn != self._turn or not self.on:
                continue
            voice, speed = self.choices()
            self._said.append((time.monotonic(), text))
            try:
                self.speaker.say(text, voice, speed, cancelled=lambda t=turn: t != self._turn)
            except Exception:  # sound libraries raise their own types
                log.warning("Could not speak", exc_info=True)
            self._silent_since = time.monotonic()

    # The page and the tool.

    def page(self):
        voice, speed = self.choices()
        found = [("", "Automatic"), *((one, one) for one in tts.voices() if one)]
        return [
            note("No name is needed while this is on. Say «stop conversation» to end it. "
                 "Headphones give the best results."),
            buttons(button("End conversation", "off") if self.on
                    else button("Start conversation", "on")),
            form("choose", "Save", field("voice", "Voice", "select", voice, found),
                 field("speed", "Speaking speed (-5 to 5)", "number", speed)),
            buttons(button("Try the voice", "test")),
        ]

    def act_on(self, args):
        self.start()

    def act_off(self, args):
        self.stop()

    def act_choose(self, args):
        speed = max(-5, min(5, int(float(args.get("speed") or 0))))
        self.data().save({"voice": str(args.get("voice", ""))[:80], "speed": speed})
        return "Saved."

    def act_test(self, args):
        if not tts.available():
            raise FeatureError(tts.NO_VOICE)
        voice, speed = self.choices()
        persian = self.hub.controller.poll_language() == "Persian"
        words = "سلام، من ممو هستم." if persian else "Hello, I am MeMo."
        threading.Thread(target=self.speaker.say, args=(words, voice, speed), daemon=True).start()

    def tools(self):
        async def conversation(args: Args) -> str:
            if not args["on"]:
                self.stop()
                return "The voice conversation is off."
            self.start()
            return "The voice conversation is on."

        return [Tool("voice_conversation",
                     "Turn the live voice conversation on or off.",
                     obj(["on"], on={"type": "boolean"}), Risk.LOW, conversation)]
