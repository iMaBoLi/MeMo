"""Media studio: transcripts, subtitles, cutting, joining, cleaning and speaking."""

import asyncio
import base64
import os
import tempfile
from pathlib import Path

from memo.features import media
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    chart,
    field,
    form,
    note,
    text,
)
from memo.features.common import source, target
from memo.features.textactions import DATA_RULE, LANGUAGES
from memo.system import tts
from memo.system.windows import open_path
from memo.tools.base import Args, Risk, Tool, obj

ANY = media.AUDIO + media.VIDEO


class MediaStudio(Feature):
    id = "media"
    title = "Media studio"
    summary = "Transcripts, subtitles, cutting, joining and cleaning audio and video"
    group = "Studios"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.path: Path | None = None
        self.facts: dict = {}
        self.spans: list = []
        self.levels: list = []
        self.result = ""
        self.last: Path | None = None

    def hear(self, data) -> str:
        """The words in 16 kHz samples, by the speech model in use."""
        controller = self.hub.controller
        if not controller._assistant:
            raise FeatureError("MeMo is not ready yet.")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "part.wav"
            media.save_wav(path, data)
            wav = base64.b64encode(path.read_bytes()).decode()
        work = asyncio.run_coroutine_threadsafe(
            controller._llm.transcribe(wav, "Automatic"), controller._assistant.loop)
        return (work.result(timeout=600) or "").strip()

    def subtitles(self, path: Path) -> list[tuple[float, float, str]]:
        data = media.samples(path)
        cues = []
        for start, end in media.speech_spans(data)[:600]:
            words = self.hear(data[int(start * 16000):int(end * 16000)])
            if words:
                cues.append((start, end, words))
        if not cues:
            raise FeatureError("No speech was recognized.")
        return cues

    def translate_cues(self, cues, language: str):
        found = []
        for start in range(0, len(cues), 30):
            part = cues[start:start + 30]
            numbered = "\n".join(f"{n}. {c[2]}".replace("\n", " ")
                                 for n, c in enumerate(part, 1))
            reply = self.hub.ask(
                f"Translate each numbered line into {language}, keeping the numbers, one per "
                f"line. {DATA_RULE}", numbered)
            lines = {}
            for line in reply.splitlines():
                number, _, words = line.partition(".")
                if number.strip().isdigit():
                    lines[int(number)] = words.strip()
            found += [(a, b, lines.get(n, words)) for n, (a, b, words) in enumerate(part, 1)]
        return found

    def cut(self, path: Path, start: float, end: float, output: str = "",
            quality: str = "medium") -> Path:
        made = target(output, path.with_name(f"{path.stem}-cut{path.suffix}"))
        return media.write([(path, start, end)], made, quality)

    def clips(self, path: Path, count: int, seconds: float) -> list[Path]:
        """Short clips from the parts of a recording with the most talking."""
        spans = media.speech_spans(media.samples(path))
        total = media.info(path)["seconds"]
        scored = []
        for start, _ in spans:
            end = min(total, start + seconds)
            talk = sum(max(0, min(b, end) - max(a, start)) for a, b in spans)
            scored.append((talk, start, end))
        chosen: list[tuple[float, float]] = []
        for _, start, end in sorted(scored, key=lambda s: (-s[0], s[1])):
            if len(chosen) < count and all(end <= a or start >= b for a, b in chosen):
                chosen.append((start, end))
        if not chosen:
            raise FeatureError("No parts with sound were found.")
        return [self.cut(path, a, b) for a, b in sorted(chosen)]

    def tools(self) -> list[Tool]:
        async def media_edit(args: Args) -> str:
            path = source(args["path"], ANY)
            if args["action"] == "extract_audio":
                made = target(args.get("output", ""), path.with_suffix(".mp3"))
                await asyncio.to_thread(media.write, [(path, 0, 0)], made)
            elif args["action"] == "cut":
                made = await asyncio.to_thread(
                    self.cut, path, args.get("start", 0), args.get("end", 0),
                    args.get("output", ""))
            else:
                other = source(args.get("second", ""), ANY)
                made = target(args.get("output", ""),
                              path.with_name(f"{path.stem}-joined{path.suffix}"))
                await asyncio.to_thread(media.write, [(path, 0, 0), (other, 0, 0)], made)
            return f"Saved {made}."

        async def speak_to_file(args: Args) -> str:
            made = target(args.get("path", ""), Path.home() / "speech.wav")
            try:
                await asyncio.to_thread(tts.to_wav, args["text"], made)
            except OSError as error:
                raise FeatureError(str(error)) from error
            return f"Saved {made}."

        return [
            Tool("media_edit",
                 "Cut (start/end in seconds), join with a second file, or extract the sound of "
                 "an audio or video file. Saves a new file.",
                 obj(["path", "action"], path={"type": "string"},
                     action={"type": "string", "enum": ["cut", "join", "extract_audio"]},
                     start={"type": "integer"}, end={"type": "integer"},
                     second={"type": "string"}, output={"type": "string"}),
                 Risk.MEDIUM, media_edit),
            Tool("speak_to_file", "Turn text into a spoken WAV file with the system voice.",
                 obj(["text"], text={"type": "string"}, path={"type": "string"}), Risk.MEDIUM,
                 speak_to_file),
        ]

    def page(self):
        blocks = [form("load", "Open", field("path", "Audio or video file", "file"))]
        if self.path:
            f = self.facts
            blocks += [
                text(f"{self.path.name}  ·  {f['seconds']}s"
                     + (f"  ·  {f['width']}×{f['height']}" if f["video"] else "")),
                chart("Timeline", self.levels, "bar"),
                text("\n".join(f"{media.stamp(a)} – {media.stamp(b)}" for a, b in self.spans[:60])),
                form("cut", "Cut", field("start", "Start (seconds)", "number", 0),
                     field("end", "End (seconds)", "number", f["seconds"])),
                form("join", "Join", field("second", "Add this file after it", "file")),
                buttons(button("Extract the sound", "extract"),
                        button("Reduce noise", "clean"),
                        button("Transcribe", "transcribe"),
                        button("Make subtitles", "subtitle")),
                form("clips", "Make clips", field("count", "How many", "number", 3),
                     field("seconds", "Seconds each", "number", 30)),
            ]
            if self.last:
                blocks.append(buttons(button("Preview the result", "preview")))
        blocks += [
            form("retime", "Fix timing", field("path", "Subtitle file (.srt)", "file"),
                 field("shift", "Shift (seconds)", "text", "0"),
                 field("scale", "Speed factor", "text", "1")),
            form("translate", "Translate subtitles", field("path", "Subtitle file (.srt)", "file"),
                 field("language", "Language", "select", "Persian", LANGUAGES)),
            form("speak", "Text to speech", field("text", "Text", "textarea"),
                 field("path", "File name", "text", "speech.wav")),
            note("Everything is processed on this computer."),
        ]
        if self.result:
            blocks.append(text(self.result))
        return blocks

    def _need(self) -> Path:
        if not self.path:
            raise FeatureError("Choose a file first.")
        return self.path

    def _made(self, path: Path) -> dict:
        self.last = path
        return {"message": "Saved.", "output": str(path)}

    def act_load(self, args):
        path = source(args.get("path"), ANY)
        self.facts = media.info(path)
        self.path, self.spans, self.levels, self.result, self.last = path, [], [], "", None
        if self.facts["audio"]:
            import numpy as np

            data = media.samples(path, 8000)
            self.spans = media.speech_spans(data, 8000)
            parts = np.array_split(np.abs(data.astype(np.float64)), min(60, max(1, len(data))))
            step = len(data) / 8000 / len(parts)
            self.levels = [[int(n * step), int(p.mean())] for n, p in enumerate(parts) if len(p)]

    def act_cut(self, args):
        path = self._need()
        return self._made(self.cut(path, float(args.get("start") or 0),
                                   float(args.get("end") or 0)))

    def act_join(self, args):
        path, other = self._need(), source(args.get("second"), ANY)
        made = target("", path.with_name(f"{path.stem}-joined{path.suffix}"))
        return self._made(media.write([(path, 0, 0), (other, 0, 0)], made))

    def act_extract(self, _):
        path = self._need()
        return self._made(media.write([(path, 0, 0)], target("", path.with_suffix(".mp3"))))

    def act_clean(self, _):
        path = self._need()
        made = target("", path.with_name(f"{path.stem}-clean.wav"))
        media.save_wav(made, media.denoise(media.samples(path)))
        return self._made(made)

    def act_transcribe(self, _):
        cues = self.subtitles(self._need())
        self.result = " ".join(words for *_, words in cues)

    def act_subtitle(self, _):
        path = self._need()
        made = target("", path.with_suffix(".srt"))
        made.write_text(media.to_srt(self.subtitles(path)), "utf-8")
        return self._made(made)

    def act_clips(self, args):
        made = self.clips(self._need(), max(1, min(10, int(args.get("count") or 3))),
                          max(5.0, float(args.get("seconds") or 30)))
        self.last = made[0]
        return {"message": "Saved.", "output": "\n".join(str(p) for p in made)}

    def act_preview(self, _):
        if self.last:
            open_path(os.fspath(self.last))

    def _cues(self, args):
        path = source(args.get("path"), (".srt",))
        cues = media.parse_srt(path.read_text(encoding="utf-8-sig", errors="replace"))
        if not cues:
            raise FeatureError("No subtitles were found in that file.")
        return path, cues

    def act_retime(self, args):
        path, cues = self._cues(args)
        cues = media.retime(cues, float(args.get("shift") or 0), float(args.get("scale") or 1))
        made = target("", path.with_name(f"{path.stem}-fixed.srt"))
        made.write_text(media.to_srt(cues), "utf-8")
        return self._made(made)

    def act_translate(self, args):
        path, cues = self._cues(args)
        language = args.get("language") if args.get("language") in LANGUAGES else "Persian"
        made = target("", path.with_name(f"{path.stem}-{language}.srt"))
        made.write_text(media.to_srt(self.translate_cues(cues, language)), "utf-8")
        return self._made(made)

    def act_speak(self, args):
        words = str(args.get("text", "")).strip()
        if not words:
            raise FeatureError("Write a text first.")
        made = target(args.get("path"), Path.home() / "speech.wav")
        try:
            tts.to_wav(words, made)
        except OSError as error:
            raise FeatureError(str(error)) from error
        return self._made(made)
