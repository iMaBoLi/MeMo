"""Audio and video on this computer, with the FFmpeg libraries that come with PyAV."""

from fractions import Fraction
from pathlib import Path

from memo.features.base import FeatureError

AUDIO = (".wav", ".mp3", ".m4a", ".flac", ".ogg", ".opus", ".aac")
VIDEO = (".mp4", ".mkv", ".mov", ".webm", ".avi")
_AUDIO_CODEC = {".wav": "pcm_s16le", ".mp3": "libmp3lame", ".m4a": "aac", ".flac": "flac",
                ".ogg": "libopus", ".opus": "libopus", ".aac": "aac", ".mp4": "aac",
                ".mkv": "aac", ".mov": "aac", ".avi": "libmp3lame", ".webm": "libopus"}
# quality: (video CRF, audio bit rate)
QUALITY = {"high": (20, 192_000), "medium": (26, 128_000), "low": (32, 80_000)}
_TIME = Fraction(1, 90000)


def _av():
    try:
        import av
    except ImportError as error:
        raise FeatureError("The audio and video libraries are not installed.") from error
    return av


def info(path: Path) -> dict:
    av = _av()
    try:
        with av.open(str(path)) as source:
            video = next(iter(source.streams.video), None)
            return {
                "seconds": round((source.duration or 0) / av.time_base, 2),
                "video": bool(video), "audio": bool(source.streams.audio),
                "width": video.codec_context.width if video else 0,
                "height": video.codec_context.height if video else 0,
            }
    except (av.error.FFmpegError, ValueError) as error:
        raise FeatureError("This is not a readable audio or video file.") from error


def estimate(seconds: float, quality: str, video: bool, height: int = 720) -> int:
    """A rough size of the result in bytes."""
    _, audio = QUALITY[quality]
    picture = {"high": 4_000_000, "medium": 2_000_000, "low": 900_000}[quality]
    picture = int(picture * ((height or 720) / 720) ** 2) if video else 0
    return int(seconds * (audio + picture) / 8)


def write(parts: list[tuple[Path, float, float]], output: Path, quality: str = "medium",
          height: int = 0) -> Path:
    """The parts [(file, start, end; 0 = to the end)] one after another, as one file."""
    av = _av()
    crf, bit_rate = QUALITY[quality]
    kind = output.suffix.lower()
    if kind not in AUDIO + VIDEO:
        raise FeatureError("Choose an audio or video format.")
    facts = [info(path) for path, _, _ in parts]
    pictures = kind in VIDEO and all(f["video"] for f in facts)
    sounds = all(f["audio"] for f in facts)
    if not pictures and not sounds:
        raise FeatureError("These files have no sound, or cannot be joined together.")
    try:
        with av.open(str(output), "w") as target:
            video = audio = None
            if pictures:
                name = "libopus" if kind == ".webm" else ""
                codec = "mpeg4" if name or "libx264" not in av.codecs_available else "libx264"
                if kind == ".webm":
                    codec = "libvpx-vp9" if "libvpx-vp9" in av.codecs_available else ""
                    if not codec:
                        raise FeatureError("WebM video cannot be written here. Choose MP4.")
                first = facts[0]
                tall = min(height or first["height"], first["height"]) // 2 * 2
                wide = round(first["width"] * tall / first["height"] / 2) * 2
                video = target.add_stream(codec, rate=30)
                shape = video.codec_context
                shape.width, shape.height, shape.pix_fmt = wide, tall, "yuv420p"
                video.codec_context.time_base = _TIME
                if codec == "libx264":
                    video.options = {"crf": str(crf), "preset": "veryfast"}
            if sounds:
                codec = _AUDIO_CODEC[kind]
                rate = 48000 if codec == "libopus" else 44100
                audio = target.add_stream(codec, rate=rate)
                audio.layout = "stereo"
                if codec not in ("pcm_s16le", "flac"):
                    audio.bit_rate = bit_rate
                audio.codec_context.open()
                resampler = av.AudioResampler(audio.codec_context.format.name, "stereo", rate)
                fifo = av.AudioFifo()
            written = 0  # audio samples so far
            offset, last = 0.0, -1
            for (path, start, end), fact in zip(parts, facts, strict=True):
                end = min(end or fact["seconds"] or 1e9, fact["seconds"] or 1e9)
                if end <= start:
                    raise FeatureError("The end must be after the start.")
                with av.open(str(path)) as source:
                    if start:
                        source.seek(int(start * av.time_base))
                    wanted = [s for s in (
                        source.streams.video[0] if video else None,
                        source.streams.audio[0] if audio else None) if s]
                    done = set()
                    for packet in source.demux(wanted):
                        for frame in packet.decode():
                            at = frame.time
                            if at is None or at < start - 0.001:
                                continue
                            if at >= end:
                                done.add(packet.stream.index)
                                continue
                            if packet.stream.type == "video":
                                pts = max(last + 1, int((offset + at - start) / _TIME))
                                last = pts
                                made = frame.reformat(shape.width, shape.height, "yuv420p")
                                made.pts, made.time_base = pts, _TIME
                                made.pict_type = 0
                                target.mux(video.encode(made))
                            else:
                                frame.pts = None
                                for made in resampler.resample(frame):
                                    made.pts = None
                                    fifo.write(made)
                                size = audio.codec_context.frame_size or 1024
                                while fifo.samples >= size:
                                    chunk = fifo.read(size)
                                    chunk.pts = written
                                    written += chunk.samples
                                    target.mux(audio.encode(chunk))
                        if len(done) == len(wanted):
                            break
                offset += end - start
            if audio:
                if fifo.samples:
                    chunk = fifo.read(fifo.samples, partial=True)
                    chunk.pts = written
                    target.mux(audio.encode(chunk))
                target.mux(audio.encode(None))
            if video:
                target.mux(video.encode(None))
    except (av.error.FFmpegError, ValueError) as error:
        output.unlink(missing_ok=True)
        raise FeatureError(f"The file could not be written: {str(error)[:200]}") from error
    except FeatureError:
        output.unlink(missing_ok=True)
        raise
    return output


def samples(path: Path, rate: int = 16000, longest: float = 4 * 3600):
    """The sound as mono 16-bit samples in a numpy array."""
    import numpy as np

    av = _av()
    found, total = [], 0
    try:
        with av.open(str(path)) as source:
            if not source.streams.audio:
                raise FeatureError("This file has no sound.")
            resampler = av.AudioResampler("s16", "mono", rate)
            for frame in source.decode(source.streams.audio[0]):
                for made in resampler.resample(frame):
                    found.append(made.to_ndarray().reshape(-1))
                    total += made.samples
                if total > longest * rate:
                    break
    except (av.error.FFmpegError, ValueError) as error:
        raise FeatureError("This is not a readable audio or video file.") from error
    return np.concatenate(found) if found else np.zeros(0, dtype=np.int16)


def save_wav(path: Path, data, rate: int = 16000) -> None:
    import wave

    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(data.astype("<i2").tobytes())


def speech_spans(data, rate: int = 16000, longest: float = 8.0) -> list[tuple[float, float]]:
    """Where there is sound, as (start, end) seconds, split at quiet places."""
    import numpy as np

    step = rate // 20  # 50 ms
    count = len(data) // step
    if not count:
        return []
    blocks = data[: count * step].astype(np.float64).reshape(count, step)
    loud = np.sqrt((blocks**2).mean(axis=1))
    floor = max(150.0, float(np.percentile(loud, 15)) * 2.5)
    floor = min(floor, float(loud.max()) * 0.5)
    spans, start, quiet = [], None, 0
    for index, level in enumerate(loud):
        if level > floor:
            start, quiet = index if start is None else start, 0
        elif start is not None:
            quiet += 1
        if start is not None and (quiet >= 8 or (index - start) * 0.05 >= longest):
            spans.append((start * 0.05, (index - quiet + 1) * 0.05))
            start, quiet = None, 0
    if start is not None:
        spans.append((start * 0.05, (count - quiet) * 0.05))
    return [(round(a, 2), round(b, 2)) for a, b in spans if b - a >= 0.2]


def denoise(data, rate: int = 16000, strength: float = 1.6):
    """Spectral gating: what is as quiet as the quietest moments is turned down."""
    import numpy as np

    size, hop = 512, 128
    if len(data) < size * 4:
        return data
    window = np.hanning(size)
    padded = np.concatenate([np.zeros(size), data.astype(np.float64), np.zeros(size)])
    frames = np.stack([padded[i:i + size] * window
                       for i in range(0, len(padded) - size, hop)])
    spectrum = np.fft.rfft(frames, axis=1)
    level = np.abs(spectrum)
    noise = np.percentile(level[level.sum(axis=1) > 1e-6], 10, axis=0)
    gain = np.clip((level - strength * noise * 1.5) / (level + 1e-9), 0.08, 1.0)
    clean = np.fft.irfft(spectrum * gain, size, axis=1) * window
    out, weight = np.zeros(len(padded)), np.zeros(len(padded))
    for number, frame in enumerate(clean):
        at = number * hop
        out[at:at + size] += frame
        weight[at:at + size] += window**2
    out = out / np.maximum(weight, 1e-6)
    return np.clip(out[size:size + len(data)], -32768, 32767).astype(np.int16)


def stamp(seconds: float) -> str:
    total = max(0, round(seconds * 1000))
    hours, rest = divmod(total, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    return f"{hours:02}:{minutes:02}:{rest // 1000:02},{rest % 1000:03}"


def to_srt(cues: list[tuple[float, float, str]]) -> str:
    return "".join(f"{n}\n{stamp(a)} --> {stamp(b)}\n{words}\n\n"
                   for n, (a, b, words) in enumerate(cues, 1))


def parse_srt(content: str) -> list[tuple[float, float, str]]:
    import re

    time = r"(\d+):(\d\d):(\d\d)[,.](\d{1,3})"
    cues = []
    for block in re.split(r"\n\s*\n", content.replace("\r", "")):
        if found := re.search(rf"{time}\s*-->\s*{time}[^\n]*\n(.*)", block, re.DOTALL):
            values = [int(v) for v in found.groups()[:8]]
            a, b = (h * 3600 + m * 60 + s + ms / 1000
                    for h, m, s, ms in (values[:4], values[4:]))
            cues.append((a, b, found[9].strip()))
    return cues


def retime(cues, shift: float = 0.0, scale: float = 1.0):
    return [(max(0, a * scale + shift), max(0, b * scale + shift), words)
            for a, b, words in cues if b * scale + shift > 0]
