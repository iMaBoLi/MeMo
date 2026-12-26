"""Translation with the user's model: typed or copied text, and speech from a recording."""

import asyncio
import base64
import re
import time
from pathlib import Path

from memo.features import clipboard
from memo.features.base import Feature, FeatureError, button, buttons, field, form, note, text
from memo.features.textactions import DATA_RULE, LANGUAGES
from memo.tools.base import ToolError

SCRIPTS = (("Persian", r"[پچژگ]"), ("Arabic", r"[ةإأًٌٍَُِّْ]"), ("Persian", r"[\u0600-\u06ff]"),
           ("Japanese", r"[\u3040-\u30ff]"), ("Russian", r"[\u0400-\u04ff]"),
           ("Turkish", r"[ğışİ]"), ("German", r"[äöüß]"), ("French", r"[àâçéèêëîïôûù]"),
           ("Spanish", r"[ñ¿¡]"))


def detect(words: str) -> str:
    """The language as far as its letters tell; the model settles the rest."""
    for name, pattern in SCRIPTS:
        if re.search(pattern, words):
            return name
    return "English" if re.search(r"[a-zA-Z]", words) else ""


class Translate(Feature):
    id = "translate"
    title = "Translator"
    summary = "Translate text as you copy it, and speech from recordings"
    live = True

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.watching = False
        self.target = "Persian"
        self.last = self.result = ""
        self._next = 0.0
        self._busy = False

    def prompt(self, words: str, target: str) -> str:
        source = detect(words)
        known = f" It looks like {source}." if source else ""
        return f"Translate the text into {target}.{known} {DATA_RULE}"

    def translate(self, words: str, target: str) -> str:
        return self.hub.ask(self.prompt(words, target), words[:8000])

    def tick(self) -> None:
        """Live: what is copied is translated, one at a time."""
        assistant = self.hub.controller._assistant
        if not self.watching or self._busy or not assistant or time.monotonic() < self._next:
            return
        self._next = time.monotonic() + 2
        try:
            words = clipboard.read().strip()
        except ToolError:
            self.watching = False
            return
        if not words or words in (self.last, self.result) or clipboard.looks_secret(words):
            return
        self.last, self._busy = words, True

        async def work():
            try:
                self.result = await self.hub.complete(
                    self.prompt(words, self.target), words[:8000])
            except Exception as error:  # shown on the page
                self.result = str(error)
            finally:
                self._busy = False

        asyncio.run_coroutine_threadsafe(work(), assistant.loop)

    def page(self):
        blocks = [
            note("Works without internet when the model is local."),
            form("run", "Translate", field("text", "Text", "textarea"),
                 field("target", "Language", "select", self.target, LANGUAGES)),
            buttons(button("Stop live translation", "live", on=False) if self.watching
                    else button("Translate what I copy", "live", on=True)),
            form("speech", "Translate speech", field("path", "Or a WAV recording", "file"),
                 field("target", "Language", "select", self.target, LANGUAGES)),
        ]
        if self.result:
            blocks.append(text(self.result))
        return blocks

    def _target(self, args) -> str:
        if args.get("target") in LANGUAGES:
            self.target = args["target"]
        return self.target

    def act_run(self, args):
        words = str(args.get("text", "")).strip() or clipboard.read().strip()
        if not words:
            raise FeatureError("Select or copy some text first.")
        self.result = self.translate(words, self._target(args))

    def act_live(self, args):
        self.watching = bool(args.get("on"))
        self.last = ""

    def act_speech(self, args):
        path = Path(str(args.get("path", "")))
        controller = self.hub.controller
        if path.suffix.lower() != ".wav" or not path.is_file() or path.stat().st_size > 25e6:
            raise FeatureError("Choose a WAV file.")
        if not controller._assistant:
            raise FeatureError("MeMo is not ready yet.")
        wav = base64.b64encode(path.read_bytes()).decode()
        heard = asyncio.run_coroutine_threadsafe(
            controller._llm.transcribe(wav, "Automatic"), controller._assistant.loop
        ).result(timeout=300)
        if not heard:
            raise FeatureError("No speech was recognized.")
        self.result = f"{heard}\n\n{self.translate(heard, self._target(args))}"
