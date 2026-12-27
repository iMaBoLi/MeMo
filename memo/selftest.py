"""Check that a built MeMo.exe has all its parts. Run by the build scripts."""

import tempfile
import traceback
from pathlib import Path


def run(ui: Path) -> int:
    report: list[str] = []
    try:
        import subprocess

        import av  # noqa: F401
        import ctranslate2  # noqa: F401
        import sounddevice  # noqa: F401
        import webview
        from faster_whisper.vad import get_vad_model

        from memo.__main__ import window_icon
        from memo.ai import engine
        from memo.controller import Controller

        get_vad_model()
        report.append("speech libraries: ok")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            program = engine.ensure_engine(Path(folder), False, lambda count: None)
            subprocess.run([str(program), "--version"], check=True, capture_output=True, timeout=60)
        report.append("AI engine download and start: ok")

        seen: list[str] = []
        window = webview.create_window("MeMo", str(ui), js_api=Controller())

        def check() -> None:
            window.events.loaded.wait(60)
            for _ in range(60):
                text = window.evaluate_js("document.body.dataset.phase || ''")
                if text:
                    seen.append(text)
                    break
                time.sleep(1)
            window.destroy()

        import time

        webview.start(check, icon=window_icon(ui))  # a bad icon stops MeMo on Windows
        if not seen:
            raise RuntimeError("The window did not talk to the program.")
        report.append(f"window: ok ({seen[0]})")
        code = 0
    except Exception:
        report.append(traceback.format_exc())
        code = 1
    Path("selftest.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    return code
