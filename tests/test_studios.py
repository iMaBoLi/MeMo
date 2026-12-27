import asyncio
import shutil
import sys
from pathlib import Path

import pytest

from memo.controller import Controller
from memo.features import docmodel
from memo.system.secrets import Vault

PERSIAN = ("# گزارش\n\nسلام دنیا، contact a@b.com 2026-01-02\n\n- یک\n- دو\n\n"
           "| a | b |\n|--|--|\n| x | 2 |\n")


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    return tmp_path


@pytest.fixture
def features(home):
    return Controller()._hub.features


def use(feature, act, /, **args):
    result = feature.run(act, args)
    assert result["ok"], result
    return result


def call(features, name, /, **args):
    tools = {t.name: t for f in features.values() for t in f.tools()}
    return asyncio.run(tools[name].run(tools[name].validate(args)))


def test_documents_are_written_and_read_back(home, features):
    for kind in ("docx", "pdf", "md", "html", "txt"):
        call(features, "create_document", path=f"a.{kind}", content=PERSIAN, toc=True,
             header="سرتیتر")
        assert "دنیا" in docmodel.markdown(docmodel.read(home / f"a.{kind}")) or kind == "pdf"
    blocks = docmodel.read(home / "a.docx")
    assert ("h1", "گزارش") in blocks and ("li", "یک") in blocks
    assert any(k == "table" for k, _ in blocks)


def test_documents_convert_compare_and_extract_without_replacing(home, features):
    documents = features["documents"]
    (home / "old.md").write_text("# T\n\none\n")
    (home / "new.md").write_text("# T\n\ntwo a@b.com\n")
    out = use(documents, "compare", old="old.md", new="new.md")["output"]
    assert "-one" in out and "+two a@b.com" in out
    first = use(documents, "convert", path="old.md", to="docx")["output"]
    second = use(documents, "convert", path="old.md", to="docx")["output"]
    assert first != second and Path(first).exists()
    assert "a@b.com" in use(documents, "extract", path="new.md")["output"]
    assert not documents.run("convert", {"path": "/etc/passwd", "to": "md"})["ok"]
    use(documents, "draft", content="Title\n\nSome words here.")
    use(documents, "format")
    assert documents.draft.startswith("# Title")


def test_presentations_are_built_edited_and_reread(home, features):
    from pptx import Presentation

    slides = features["presentations"]
    use(slides, "draft", content="## عنوان\n- یک\n- دو\nNotes: بگو سلام\n## Data\n"
        "| name | n |\n|--|--|\n| a | 1 |\n| b | 3 |")
    use(slides, "change", number=0, title="New", points="p1\np2", notes="n")
    use(slides, "save", path="s.pptx", theme="Paper")
    use(slides, "save", path="s.pdf", theme="Paper")
    deck = Presentation(str(home / "s.pptx"))
    assert deck.slides[0].shapes.title.text == "New"
    assert deck.slides[0].notes_slide.notes_text_frame.text == "n"
    assert any(shape.has_chart for shape in deck.slides[1].shapes)
    use(slides, "file", path="s.pptx")
    assert slides.page() and (home / "s.pdf").stat().st_size > 500



CSV = "city,sales,cost\nRasht,10,5\nYazd,20,11\nRasht,30,14\nYazd,20,11\nQom,,2\nTabriz,900,400\n"


def test_data_is_questioned_checked_and_exported(home, features):
    from memo.features import tables

    analysis = features["analysis"]
    (home / "d.csv").write_text(CSV)
    use(analysis, "load", path="d.csv")
    use(analysis, "group", group="city", agg="sum", column="sales")
    assert ["Rasht", 40] in analysis.view[1]
    assert "1 duplicate" in use(analysis, "duplicates")["message"]
    use(analysis, "missing")
    assert analysis.view[1][0][0] == "Qom"
    assert "rise together" in use(analysis, "patterns")["output"]
    use(analysis, "filter", column="sales", op=">", value="15", sort="sales", desc=True)
    assert analysis.view[1][0][1] == "900"
    use(analysis, "plot", label="city", value="sales", kind="bar")
    use(analysis, "chart_export", format="png")
    for name in ("r.xlsx", "r.csv", "r.json", "r.pdf"):
        use(analysis, "save", path=name)
    assert tables.load(home / "r.xlsx")[1][0][0] == "Tabriz"
    plan = '{"agg": ["max", "cost"]}'
    assert "400" in call(features, "analyze_data", path="d.csv", plan=plan)
    with pytest.raises(tables.FeatureError):
        call(features, "analyze_data", path="d.csv", plan="__import__('os')")
    assert tables.safe_cell("=cmd()") == "'=cmd()"
    assert analysis.page()


def test_spreadsheet_changes_wait_until_saved(home, features):
    import openpyxl

    sheet = features["spreadsheet"]
    book = openpyxl.Workbook()
    for row in (["name", "n"], ["a", 1], ["b", 2], ["a", "=B3/0"], ["x", "=SUM(B5:B5)"]):
        book.active.append(row)
    book.save(home / "s.xlsx")
    original = (home / "s.xlsx").read_bytes()
    use(sheet, "load", path="s.xlsx")
    found = use(sheet, "check")["output"]
    assert "divides by zero" in found and "refers to itself" in found
    use(sheet, "cell", cell="C1", value="total")
    use(sheet, "cell", cell="B4", value="5")
    use(sheet, "cell", cell="B5", value="1")
    use(sheet, "summary", group="name", value="n", agg="sum")
    use(sheet, "graph", range="A1:B3", kind="bar")
    use(sheet, "format")
    assert not sheet.run("cell", {"cell": "A1", "value": '=WEBSERVICE("x")'})["ok"]
    assert sheet.page() and (home / "s.xlsx").read_bytes() == original
    made = use(sheet, "save", path="t.xlsx")["output"]
    result = openpyxl.load_workbook(made)
    assert [c.value for c in result["Summary"]["A"]][1:] == ["a", "b", "x"]
    assert result.worksheets[0]._charts is not None
    assert "C1" in use(sheet, "compare", first="s.xlsx", second="t.xlsx")["output"]
    assert "SUM" in use(sheet, "explain", formula="=SUM(A1:A3)")["output"]


def tone(path, seconds=4, rate=16000):
    import numpy as np

    from memo.features import media

    t = np.arange(seconds * rate) / rate
    data = (np.sin(2 * np.pi * 300 * t) * 8000 * ((t % 2) < 1)).astype(np.int16)
    noise = np.random.default_rng(1).normal(0, 200, len(t)).astype(np.int16)
    media.save_wav(path, data + noise)


def video(path):
    import av
    import numpy as np

    with av.open(str(path), "w") as out:
        picture = out.add_stream("mpeg4", rate=10)
        picture.width, picture.height, picture.pix_fmt = 64, 48, "yuv420p"
        sound = out.add_stream("aac", rate=44100)
        for n in range(20):
            frame = av.VideoFrame.from_ndarray(np.full((48, 64, 3), n * 10, np.uint8), "rgb24")
            out.mux(picture.encode(frame))
        for n in range(86):
            frame = av.AudioFrame.from_ndarray(np.zeros((1, 1024), np.float32), "fltp", "mono")
            frame.sample_rate, frame.pts = 44100, n * 1024
            out.mux(sound.encode(frame))
        out.mux(picture.encode(None))
        out.mux(sound.encode(None))


def test_sound_and_video_are_cut_joined_and_cleaned(home, features):
    from memo.features import media

    tone(home / "a.wav")
    video(home / "v.mp4")
    studio = features["media"]
    use(studio, "load", path="a.wav")
    assert len(studio.spans) == 2 and studio.page()
    cut = Path(use(studio, "cut", start=1, end=3)["output"])
    assert media.info(cut)["seconds"] == pytest.approx(2, abs=0.1)
    joined = Path(use(studio, "join", second="a.wav")["output"])
    assert media.info(joined)["seconds"] == pytest.approx(8, abs=0.1)
    clean = media.samples(Path(use(studio, "clean")["output"]))
    before = media.samples(home / "a.wav")
    assert abs(clean[20000:30000]).mean() < abs(before[20000:30000]).mean() * 0.6
    mp3 = Path(use(studio, "extract")["output"])
    assert media.info(mp3)["audio"]
    out = call(features, "media_edit", path="v.mp4", action="cut", start=0, end=1)
    made = media.info(home / "v-cut.mp4")
    assert "v-cut" in out and made["video"] and made["seconds"] == pytest.approx(1, abs=0.25)


def test_subtitles_are_read_retimed_and_written(home, features):
    from memo.features import media

    (home / "s.srt").write_text("1\n00:00:01,000 --> 00:00:02,500\nسلام\n")
    made = use(features["media"], "retime", path="s.srt", shift="2", scale="1")["output"]
    assert media.parse_srt(Path(made).read_text()) == [(3.0, 4.5, "سلام")]


def test_a_recording_becomes_subtitles(home, features, monkeypatch):
    tone(home / "a.wav")
    studio = features["media"]
    monkeypatch.setattr(studio, "hear", lambda data: f"{len(data) // 16000} second")
    use(studio, "load", path="a.wav")
    made = Path(use(studio, "subtitle")["output"]).read_text()
    assert "00:00:00,000 -->" in made and "second" in made
    assert len(use(studio, "clips", count=2, seconds=5)["output"].splitlines()) == 1


def test_speech_is_written_with_the_system_voice(home, features):
    from memo.system import tts

    if not tts.available():
        pytest.skip("no system voice")
    made = use(features["media"], "speak", text="hello world", path="x.wav")["output"]
    assert Path(made).stat().st_size > 2000


def test_files_are_converted_singly_and_in_a_folder(home, features):
    from PIL import Image

    Image.new("RGBA", (400, 300), (255, 0, 0, 128)).save(home / "p.png")
    (home / "d.csv").write_text("a,b\n1,2\n")
    center = features["convert"]
    use(center, "one", path="p.png", to="jpg", quality="low", height=100)
    assert Image.open(home / "p.jpg").size == (133, 100)
    assert "400×300" in use(center, "estimate", path="p.png", to="webp")["output"]
    use(center, "one", path="d.csv", to="xlsx")
    use(center, "add", name="Mine", to="webp", quality="high", height=0)
    use(center, "preset", path="p.png", name="Mine")
    assert (home / "p.webp").exists()
    assert "1 files" in use(center, "many", folder=".", kind="png", to="bmp")["message"]
    assert not center.run("one", {"path": "d.csv", "to": "mp3"})["ok"]


def test_backups_are_encrypted_checked_compared_and_restored(home, features, monkeypatch):
    from memo.settings import config

    base = config.data_folder()
    (base / "data").mkdir(parents=True, exist_ok=True)
    (base / "data" / "memory.json").write_text('["old"]')
    (base / "data" / "tasks.json").write_text("[]")
    center = features["backup"]
    use(center, "password", password="correct horse")
    path = Path(use(center, "now")["output"])
    assert path.suffix == ".memobak" and b"memory" not in path.read_bytes()
    (base / "data" / "memory.json").write_text('["new"]')
    args = {"name": path.name, "password": "correct horse"}
    assert not center.run("check", {**args, "password": "wrong password"})["ok"]
    assert "intact" in use(center, "check", **args)["message"]
    assert "changed: data/memory.json" in use(center, "compare", **args)["output"]
    use(center, "restore", **args, part1=True)
    assert (base / "data" / "memory.json").read_text() == '["old"]'
    broken = bytearray(path.read_bytes())
    broken[-1] ^= 1
    path.write_bytes(bytes(broken))
    assert not center.run("check", args)["ok"]
    use(center, "setup", every="daily", keep=2, part0=True, part1=True)
    for _ in range(3):
        center.create()
    assert len(center.found()) == 2 and center.page()


def test_a_project_is_mapped_changed_with_preview_tested_and_undone(home, features, monkeypatch):
    project = home / "app"
    (project / "pkg").mkdir(parents=True)
    (project / "pkg" / "a.py").write_text("from pkg import b\ndef one():\n    return b.two()\n")
    (project / "pkg" / "b.py").write_text("def two():\n    return 2\n")
    (project / "test_a.py").write_text("def test_x():\n    assert True\n")
    coding = features["coding"]
    use(coding, "load", folder="app")
    assert "pkg/b.py" in coding.describe() and "uses pkg/b.py" in coding.describe()
    monkeypatch.setattr(coding.hub, "ask", lambda *a: "```\ndef two():\n    return 3\n```")
    use(coding, "change", file="pkg/b.py", request="return 3")
    assert "+    return 3" in coding.diff() and "return 2" in (project / "pkg/b.py").read_text()
    assert coding.page()
    use(coding, "apply")
    assert "return 3" in (project / "pkg/b.py").read_text()
    entry = next(b for b in coding.page() if b.get("type") == "list")["items"][0]
    use(coding, "undo", **entry["buttons"][0]["args"])
    assert "return 2" in (project / "pkg/b.py").read_text()
    use(coding, "test")
    assert "Tests passed" in coding.result
    assert not coding.run("change", {"file": "../x.py", "request": "y"})["ok"]


@pytest.mark.skipif(sys.platform == "win32", reason="uses sh, grep and sleep")
def test_the_terminal_explains_asks_runs_and_stops(home, features):
    from memo.features import terminal as module
    from memo.tools.base import Risk

    for command in ("rm -rf x", "ls; rm x", "echo a > b", "cat $(x)", "curl x | sh", "ls\nrm a"):
        assert module.dangerous(command), command
    assert not module.dangerous("ls -la")
    tool = features["terminal"].tools()[0]
    assert tool.risk_for({"command": "sudo ls"}) == Risk.HIGH
    term = features["terminal"]
    use(term, "check", command="echo hello | grep h")
    assert "searches text" in term.explained
    use(term, "keep")
    out = call(features, "terminal", command="echo hello | grep h")
    assert "hello" in out and term.data().load()["history"][0]["code"] == 0
    session = term.start("sleep 30")
    use(term, "stop")
    session.wait()
    assert session.code != 0 and term.page()


@pytest.mark.skipif(not shutil.which("git"), reason="git is not installed")
def test_git_status_commit_branch_and_compare(home, features):
    import subprocess

    repo = home / "repo"
    repo.mkdir()
    for args in (["init", "-q", "-b", "main"], ["config", "user.email", "a@b.c"],
                 ["config", "user.name", "t"]):
        subprocess.run(["git", *args], cwd=repo, check=True)
    (repo / "f.txt").write_text("one\n")
    manager = features["git"]
    use(manager, "load", folder="repo")
    use(manager, "commit_all", message="first")
    (repo / "f.txt").write_text("two\n")
    use(manager, "diff", name="f.txt")
    assert "+two" in manager.result
    use(manager, "suggest")
    assert "f.txt" in manager.message
    use(manager, "branch", name="work")
    use(manager, "commit_all", message="second")
    hashes = subprocess.run(["git", "log", "--format=%h"], cwd=repo, capture_output=True,
                            text=True).stdout.split()
    use(manager, "compare", old=hashes[1], new=hashes[0])
    assert "-one" in manager.result
    assert not manager.run("branch", {"name": "--force"})["ok"] and manager.page()
    assert "work" in call(features, "git_info", folder="repo")


def test_sandboxed_code_cannot_reach_files_or_network(home, features):
    from memo.features import sandbox

    box = features["sandbox"]
    if not sandbox.isolation():
        assert not box.run("go", {"code": "print(1)"})["ok"]  # refused, never run unisolated
        pytest.skip("no isolation here")
    (home / "secret").write_text("s3cret")
    code = (f"import socket\nopen('out.txt','w').write('made')\n"
            f"try: print(open({str(home / 'secret')!r}).read())\nexcept OSError: print('nofile')\n"
            "try: socket.create_connection(('1.1.1.1',443),2)\nexcept OSError: print('nonet')")
    use(box, "go", code=code, language="python", seconds=20, memory=512)
    box.run_.reader.join(30)
    assert "nofile" in box.run_.output and "nonet" in box.run_.output, box.run_.output
    out = use(box, "keep", name="out.txt")["output"]
    assert Path(out).read_text() == "made"
    use(box, "go", code="while True: pass", seconds=1)
    box.run_.reader.join(10)
    assert box.run_.code != 0 and box.page()
    use(box, "clear")


def test_requests_are_sent_chained_checked_and_shared_without_keys(home, features):
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    seen = []

    class Server(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def answer(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            seen.append((self.command, self.path, self.headers.get("Authorization"), body))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"items": [{"id": 7}]}).encode())

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = answer

    server = HTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    api = features["api"]
    use(api, "variables", variables=f"base={base}")
    use(api, "send", name="list", method="GET", url="{{base}}/a?x=1", query="y=2",
        tests="status 200\njson items.0.id == 7\ntime < 9000", save="id=items.0.id")
    use(api, "send", name="change", method="PATCH", url="{{base}}/items/{{id}}",
        headers="Authorization: Bearer secret1", body='{"a":1}', tests="status 201")
    use(api, "run_all")
    assert "2 requests, 1 failed" in api.report and api.page()
    assert seen[0][1] == "/a?x=1&y=2" and seen[1][:3] == ("PATCH", "/items/7", "Bearer secret1")
    path = Path(use(api, "export", path="c.json")["output"])
    assert "secret1" not in path.read_text() and "{{authorization}}" in path.read_text()
    use(api, "import", path="c.json")
    server.shutdown()


def test_database_is_read_only_until_a_change_is_confirmed(home, features):
    import sqlite3

    db = sqlite3.connect(home / "s.db")
    db.executescript("create table t(name text, n int); insert into t values('a',1),('b',2);")
    db.commit()
    db.close()
    explorer = features["database"]
    use(explorer, "load", path="s.db")
    use(explorer, "browse", table="t", words="b")
    assert explorer.view[1] == [["b", 2]]
    use(explorer, "query", sql="delete from t")
    assert explorer.pending and "2" in call(features, "database_query", path="s.db",
                                            sql="select count(*) from t")
    for bad in ("delete from t", "with x as (select 1) delete from t",
                f"attach '{home / 'o.db'}' as o"):
        with pytest.raises(Exception, match="allowed|failed"):
            call(features, "database_query", path="s.db", sql=bad)
    out = use(explorer, "apply")["output"]
    assert Path(out.split(": ", 1)[1]).exists()
    use(explorer, "query", sql="select * from t")
    assert explorer.view[1] == [] and explorer.page()


def test_folders_are_analyzed_sorted_back_and_archives_opened_safely(home, features):
    import zipfile

    mess = home / "mess"
    mess.mkdir()
    for name, content in (("a.jpg", "same"), ("b.jpg", "same"), ("c.pdf", "other")):
        (mess / name).write_text(content)
    archive = features["archive"]
    use(archive, "load", folder="mess")
    assert "1 groups" in use(archive, "same")["message"]
    use(archive, "report")
    assert "Pictures: 2 files" in archive.result
    use(archive, "sort")
    assert (mess / "a.jpg").exists() and archive.page()
    use(archive, "move")
    assert (mess / "Pictures" / "a.jpg").exists() and (mess / "Documents" / "c.pdf").exists()
    use(archive, "back")
    assert (mess / "a.jpg").exists()
    with zipfile.ZipFile(home / "evil.zip", "w") as made:
        made.writestr("../escape.txt", "x")
        made.writestr("ok/fine.txt", "y")
    use(archive, "look", path="evil.zip")
    use(archive, "open", path="evil.zip")
    assert (home / "evil extracted/ok/fine.txt").read_text() == "y"
    assert not (home / "escape.txt").exists()
    use(archive, "pack", path="mess")
    assert zipfile.ZipFile(home / "mess.zip").namelist()


def test_a_file_without_an_ending_is_sorted_by_its_content(home):
    from memo.features.archive import kind_of

    (home / "scan").write_bytes(b"%PDF-1.7")
    assert kind_of(home / "scan") == "Documents"


def test_the_knowledge_graph_is_built_from_notes_and_can_be_corrected(home, features,
                                                                     monkeypatch):
    graph = features["graph"]
    data = graph.hub.data_dir / "data"
    data.mkdir(parents=True, exist_ok=True)
    (data / "notes.txt").write_text(
        "2026-01-02 10:00  Sara Ahmadi works on [[Atlas]] #python\n"
        "2026-01-03 10:00  Ali Rezaei reviews [[Atlas]]\n", "utf-8")
    near, further = graph.related("sara ahmadi")
    assert {e["b"] for e in near} | {e["a"] for e in near} >= {"Atlas", "python"}
    assert ("Ali Rezaei", "Atlas") in further
    use(graph, "search", words="atlas")
    page = graph.page()
    assert any(b["type"] == "graph" for b in page)
    use(graph, "cut", a="Atlas", b="Ali Rezaei")
    assert not any("Ali Rezaei" in (e["a"], e["b"]) for e in graph.related("Atlas")[0])
    use(graph, "rename", name="Atlas 2")
    assert graph.related("Atlas 2")[0]
    monkeypatch.setattr(graph.hub, "ask", lambda *_: '[["Atlas 2", "Budget", 0]]')
    assert "1 connections" in use(graph, "extract")["message"]
    assert "Budget" in call(features, "connections", name="Atlas 2")


def test_the_timeline_gathers_and_filters_events(home, features):
    timeline = features["timeline"]
    use(features["projects"], "create", name="Atlas")
    use(timeline, "add", date="2026-03-01", text="kick off", project="Atlas")
    use(timeline, "add", date="2026-04-01", text="other thing")
    assert [r.text for r in timeline.select(project="Atlas")] == ["kick off"]
    assert [r.text for r in timeline.select(since="2026-03-15", kind="Added")] == ["other thing"]
    use(timeline, "show", words="kick")
    assert timeline.page()
    assert "kick off" in call(features, "search_timeline", words="kick")
    use(timeline, "remove", date="2026-03-01", text="kick off")
    assert not timeline.select(words="kick")
    assert not timeline.run("show", {"from": "soon"})["ok"]


def test_activity_is_summed_up_and_recording_can_be_stopped(home, features):
    insights = features["insights"]
    controller = insights.hub.controller
    controller._emit("transcript", text="open the browser")
    controller._emit("transcript", text="open the browser")
    assert "Commands: 2" in insights.report(1) and insights.page()
    use(insights, "record", on=False)
    controller._emit("transcript", text="secret thing")
    assert len(controller.command_history()) == 2
    use(insights, "clear")
    assert not controller.command_history()
    assert "Commands: 0" in call(features, "activity_report", period="week")


def test_suggestions_wait_for_the_user_and_learn(home, features):
    suggest = features["suggestions"]
    controller = suggest.hub.controller
    for _ in range(3):
        controller._emit("transcript", text="summarize my inbox")
    (home / "t.csv").write_text("a\n1\n")
    use(suggest, "choose", path="t.csv")
    found = suggest.found()
    shortcut = next(s for s in found if s.get("do") == "shortcut")
    opener = next(s for s in found if s.get("feature") == "analysis")
    assert not features["workflows"].data().load() and suggest.page()
    assert use(suggest, "accept", id=opener["id"])["open"] == "analysis"
    use(suggest, "accept", id=shortcut["id"])
    assert features["workflows"].data().load()[0]["steps"][0]["command"] == "summarize my inbox"
    assert shortcut["id"] not in {s["id"] for s in suggest.found()}
    use(suggest, "switch", on=False)
    assert suggest.found() == []


def test_packages_are_named_exactly_and_changes_are_high_risk(home, features, monkeypatch):
    from memo.features import software

    ran = []
    monkeypatch.setattr(software, "manager", lambda: "apt-get")
    monkeypatch.setattr(software.os, "geteuid", lambda: 1000, raising=False)
    monkeypatch.setattr(software.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(software, "run", lambda argv, *a, **k: ran.append(argv) or (
        0, "Package: htop\nVersion: 3.0\nInstalled-Size: 300\nDepends: libc6\n"))
    manager = features["software"]
    use(manager, "info", name="htop")
    assert manager.chosen["Version"] == "3.0" and manager.page()
    use(manager, "install")
    assert ran[-1] == ["pkexec", "apt-get", "install", "-y", "htop"]
    for bad in ("htop-", "-o", "a b", "x;rm"):
        assert not manager.run("info", {"name": bad})["ok"]
    tools = {t.name: t for t in manager.tools()}
    assert tools["install_software"].risk_for({"name": "x"}) == software.Risk.HIGH


@pytest.mark.skipif(sys.platform == "win32", reason=".desktop files are for Linux")
def test_startup_entries_can_be_disabled_and_enabled(home, features):
    from memo.features import software

    folder = software.autostart_folder()
    folder.mkdir(parents=True)
    (folder / "a.desktop").write_text("[Desktop Entry]\nType=Application\nExec=a\n")
    use(features["software"], "startup", name="a.desktop", on=False)
    assert software.startup()[0]["on"] is False
    use(features["software"], "startup", name="a.desktop", on=True)
    assert software.startup()[0]["on"] is True


def test_the_network_is_measured_and_logs_are_explained(home, features):
    import socket

    from memo.features import network

    server = socket.create_server(("127.0.0.1", 0))
    port = server.getsockname()[1]
    feature = features["network"]
    use(feature, "test", host=f"127.0.0.1:{port}")
    assert "Packet loss: 0%" in feature.result
    server.close()
    assert network.probe("127.0.0.1", port, 2)["loss"] == 100
    (home / "net.log").write_text("x: Connection timed out\ny: Connection timed out\nDNS fail\n")
    use(feature, "log", path="net.log")
    assert feature.result.startswith("2× Connections time out.")
    assert feature.page() and feature.page()
    assert not feature.run("test", {"host": "a b"})["ok"]


def test_cleanup_offers_only_own_old_files_and_removes_on_request(home, features, monkeypatch):
    import os
    import time

    from memo.features import cleanup

    downloads = home / "Downloads"
    downloads.mkdir()
    (downloads / "old.bin").write_bytes(b"1" * 100)
    (downloads / "new.bin").write_bytes(b"1")
    (home / "secret.txt").write_text("keep")
    (downloads / "link").symlink_to(home / "secret.txt")
    past = time.time() - 200 * 86400
    os.utime(downloads / "old.bin", (past, past))
    monkeypatch.setattr(cleanup, "places", lambda: {
        "downloads": (downloads, "Downloads not used for 90 days", 90 * 86400)})
    removed = []
    monkeypatch.setattr(cleanup, "send2trash", lambda p: removed.append(p) or p.unlink())
    feature = features["cleanup"]
    use(feature, "scan")
    assert [p.name for p, _ in feature.found["downloads"]] == ["old.bin"] and not removed
    use(feature, "details", key="downloads")
    assert feature.page()
    use(feature, "clean", key="downloads")
    assert [p.name for p in removed] == ["old.bin"] and (home / "secret.txt").exists()


def test_a_language_can_be_added_and_corrected_without_code(home, features):
    from memo.features import localization

    studio = features["localization"]
    use(studio, "add", code="de", name="Deutsch", rtl=False)
    use(studio, "translate", lines="Search | Suchen")
    assert studio.hub.controller.ui_language("de")["strings"] == {"Search": "Suchen"}
    assert "de" in [one["code"] for one in studio.hub.controller.ui_languages()]
    assert use(studio, "use", code="de")["language"] == "de"
    assert studio.hub.controller._prefs["UI_LANGUAGE"] == "de"
    assert not studio.run("translate", {"lines": "Use {{name}} anywhere to insert a variable."
                                                 " | x"})["ok"]
    path = use(studio, "export", path="de.json")["output"]
    assert "1 translations" in use(studio, "import", path=path)["message"]
    use(studio, "open", code="fa")
    use(studio, "translate", lines="Search | بگرد")
    assert studio.hub.controller.ui_language("fa")["strings"]["Search"] == "بگرد"
    use(studio, "search", words="search")
    assert studio.page()
    assert localization.check(localization.builtin()) == ([], [])


def test_quality_finds_broken_modules_and_unnamed_controls(home, features, monkeypatch):
    from memo.features import quality

    assert quality.dependencies(["httpx>=999"])[0][1] is False
    assert quality.accessibility('<html lang="en"><img src=x><button></button>'
                                 "<label>a<input></label></html>") == [
        "Picture without a description (line 1)", "Button without a name (line 1)"]
    centre = features["quality"]
    monkeypatch.setattr(features["cleanup"], "page", lambda: 1 / 0)
    use(centre, "check")
    health = dict((name, ok) for name, ok, _ in centre.results[0][1])
    assert health["cleanup"] is False and health["network"] is True
    assert centre.page()
    assert "FAIL cleanup" in Path(use(centre, "export")["output"]).read_text("utf-8")


def test_pictures_are_edited_locally(home, features):
    from PIL import Image, ImageDraw

    from memo.features import imaging

    picture = Image.new("RGBA", (120, 80), "white")
    ImageDraw.Draw(picture).rectangle((40, 20, 79, 59), fill="red")
    picture.save(home / "box.png")
    studio = features["images"]
    use(studio, "open", path="box.png")
    use(studio, "cut")
    assert studio.current.getpixel((2, 2))[3] < 10 and studio.current.getpixel((60, 40))[3] > 240
    use(studio, "undo")
    use(studio, "background", color="#0000ff")
    assert studio.current.getpixel((2, 2))[:3] == (0, 0, 255)
    use(studio, "undo")
    use(studio, "erase", area=[0.3, 0.2, 0.7, 0.8])
    assert studio.current.getpixel((60, 40))[:3] == (255, 255, 255)
    use(studio, "upscale")
    assert studio.current.size == (240, 160) and studio.page()
    assert Path(use(studio, "save", path="out.jpg")["output"]).exists()
    (home / "set").mkdir()
    picture.save(home / "set" / "a.png")
    result = use(studio, "batch", folder="set", change="Watermark", value="سلام")
    assert "1 pictures" in result["message"] and (home / "set/edited/a.png").exists()
    assert imaging.load(home / "set/a.png").getpixel((2, 2)) == (255, 255, 255, 255)
    assert "Resize" in BATCH_NAMES()
    call(features, "edit_image", path="box.png", change="Resize", value="60")
    assert Image.open(home / "box edited.png").size == (60, 40)


def BATCH_NAMES():
    from memo.features.imagestudio import BATCH

    return BATCH


def test_pictures_come_from_the_chosen_engine(home, features):
    import base64
    import io
    import json

    import httpx
    from PIL import Image

    from memo.features import imagestudio

    out = io.BytesIO()
    Image.new("RGB", (8, 8), "green").save(out, "PNG")
    data = base64.b64encode(out.getvalue()).decode()
    seen = []

    def server(request):
        seen.append((request.url.path, request.headers.get("authorization"),
                     json.loads(request.content or b"{}")))
        if request.url.path.endswith("generations"):
            return httpx.Response(200, json={"data": [{"b64_json": data}]})
        if request.url.path.endswith("sd-models"):
            return httpx.Response(200, json=[{"title": "m1"}])
        return httpx.Response(200, json={"images": [data]})

    transport = httpx.MockTransport(server)
    local = imagestudio.Engine({"engine": imagestudio.ENGINES[0], "url": "http://x"}, transport)
    assert local.generate("a cat", 64, 64).size == (8, 8) and local.models() == ["m1"]
    online = imagestudio.Engine({"engine": imagestudio.ENGINES[1], "url": "http://y/v1",
                                 "key": "k"}, transport)
    assert online.generate("a cat", 64, 64).size == (8, 8)
    assert seen[0][0] == "/sdapi/v1/txt2img" and seen[-1][1] == "Bearer k"
    studio = features["images"]
    use(studio, "engine", engine=imagestudio.ENGINES[1], url="http://y/v1", key="secret")
    use(studio, "engine", engine=imagestudio.ENGINES[1], url="http://other/v1", key="")
    assert studio.data().load()["key"] == "" and "secret" not in str(studio.page())


def test_designs_are_made_varied_edited_and_kept(home, features, monkeypatch):
    from xml.etree import ElementTree

    from PIL import Image

    from memo.features import design

    studio = features["design"]
    use(studio, "make", kind="Banner", title="جشن MeMo", subtitle="Friday", action="Join",
        color="#2266ee")
    assert design.render(studio.design).size == (1500, 500)
    use(studio, "vary")
    assert len({d["background"] for d in studio.others}) == 4 and studio.page()
    use(studio, "pick", number=2)
    use(studio, "layout", layout="Bottom band")
    number = next(i for i, e in enumerate(studio.design["elements"]) if e["text"] == "Friday")
    use(studio, "edit", number=number, text="Sat <day>", size=50, color="red", x=50, y=50)
    use(studio, "add", type="circle")
    for name in ("d.svg", "d.png", "d.pdf"):
        assert Path(use(studio, "export", path=name)["output"]).stat().st_size > 500
    root = ElementTree.parse(home / "d.svg").getroot()
    assert "Sat <day>" in [t.text for t in root.iter("{http://www.w3.org/2000/svg}text")]
    assert Image.open(home / "d.png").size == (1500, 500)
    use(studio, "keep", name="mine")
    studio.design = None
    use(studio, "open", name="mine")
    assert studio.design["kind"] == "Banner"
    monkeypatch.setattr(studio.hub, "ask",
                        lambda *_: '{"title":"Sale","subtitle":"","action":"","color":"#f00"}')
    use(studio, "make", kind="Story", request="a sale")
    assert studio.design["elements"][0]["text"] == "Sale"
    assert design.readable_on("#ffffff") == "#111111"
    assert "Saved" in call(features, "make_design", title="Hi")


def test_integrations_show_limit_and_log_what_leaves(home, features):
    import json

    import httpx

    hub = features["integrations"]
    seen = []

    def server(request):
        seen.append((request.method, request.headers.get("authorization"), request.content))
        return httpx.Response(200)

    hub.transport = httpx.MockTransport(server)
    hub.vault = lambda: Vault(hub.hub.data_dir / "data" / "t.json", system=False)
    use(hub, "save", name="chat", url="https://example.com/hook", token="tok-123",
        max_chars=50, blocked="classified")
    assert hub.vault().get("chat") == "tok-123" and "tok-123" not in str(hub.page())
    assert oct(hub.vault().path.stat().st_mode)[-3:] == "600" or sys.platform == "win32"
    assert not hub.run("preview", {"name": "chat", "text": "x" * 51})["ok"]
    assert not hub.run("preview", {"name": "chat", "text": "Classified plan"})["ok"]
    use(hub, "preview", name="chat", text="hi password=hunter2")
    assert "hunter2" not in str(hub.page()) and not seen
    use(hub, "confirm")
    assert json.loads(seen[0][2]) == {"text": "hi password=***"}
    assert seen[0][1] == "Bearer tok-123"
    assert "Sent" in call(features, "send_to_service", name="chat", text="ok")
    assert "chat (Network, on)" in call(features, "list_services")
    use(hub, "save", name="chat", url="http://example.com/hook")
    assert hub.vault().get("chat") == ""
    use(hub, "save", name="chat", url="http://example.com/hook", token="t2")
    assert not hub.run("check", {"name": "chat"})["ok"]  # no token over plain http
    use(hub, "disconnect")
    assert hub.vault().get("chat") == "" and not hub.links().load()["chat"]["enabled"]
    assert not hub.run("preview", {"name": "chat", "text": "hi"})["ok"]
    assert hub.log().load()[0]["name"] == "chat"
