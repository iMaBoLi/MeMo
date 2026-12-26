import asyncio
import zipfile
from pathlib import Path

import pytest

from memo.controller import Controller
from memo.features.knowledge import Index, chunks, text_of
from memo.system import installed
from memo.tools import files

DESKTOP = """[Desktop Entry]
Type=Application
Name=Painter
Comment=Draw pictures
Comment[fa]=نقاشی
Exec=painter --new %U
"""


@pytest.fixture
def home(tmp_path, monkeypatch):
    root = tmp_path / "home"
    root.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: root))
    monkeypatch.setattr(files, "protected_paths", list)
    return root


def pdf(path, words):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(300, 300)
    font = DictionaryObject(
        {NameObject(k): NameObject(v) for k, v in
         (("/Type", "/Font"), ("/Subtype", "/Type1"), ("/BaseFont", "/Helvetica"))}
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 20 200 Td ({words}) Tj ET".encode())
    page[NameObject("/Contents")] = writer._add_object(stream)
    writer.write(path)


def test_pdf_word_and_text_are_searched_in_persian_and_english(home, tmp_path):
    (home / "a.txt").write_text("قرارداد اجاره‌نامه کتاب‌ها ۱۴۰۵")
    pdf(home / "b.pdf", "invoice from the electricity company")
    with zipfile.ZipFile(home / "c.docx", "w") as archive:
        space = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        archive.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="{space}"><w:body><w:p><w:r><w:t>meeting plan</w:t></w:r>'
            "</w:p></w:body></w:document>",
        )
    (home / "broken.pdf").write_bytes(b"not a pdf")
    (home / ".secret.txt").write_text("electricity")
    assert "electricity" in text_of(home / "b.pdf")
    index = Index(tmp_path / "k.db")
    assert index.add(home) >= 3
    assert [Path(p).name for p, _ in index.search("electricity")] == ["b.pdf"]
    assert index.search("meeting")[0][0].endswith("c.docx")
    assert index.search("كتاب ها 1405")[0][0].endswith("a.txt")  # Arabic letters, Latin digits
    assert index.search('"; DROP TABLE parts; --') == []
    (home / "b.pdf").unlink()
    index.add(home)
    assert index.search("electricity") == []
    index.remove(str(home))
    assert index.roots() == []
    assert max(map(len, chunks("x" * 5000))) <= 900


def test_the_page_refuses_folders_outside_home(home, tmp_path):
    app = Controller()
    assert app.feature("knowledge", "add", {"path": str(tmp_path)})["ok"] is False
    assert app.feature("knowledge", "add", {"path": str(home)})["ok"] is False


def test_apps_are_parsed_found_and_started_without_a_shell(monkeypatch):
    entry = installed.parse_desktop(DESKTOP)
    assert installed.command_of(entry["run"]) == ["painter", "--new"]
    assert installed.parse_desktop(DESKTOP + "NoDisplay=true\n") is None
    started = []
    monkeypatch.setattr(installed, "scan", lambda: [{**entry, "path": "/p.desktop"}])
    monkeypatch.setattr(installed, "launch", started.append)
    app = Controller()
    feature = app._hub.features["apps"]
    for query in ("paint", "draw", "نقاشی"):
        assert feature.find(query)[0]["name"] == "Painter"
    assert feature.find("zzz") == []
    assert app.feature("apps", "shortcut", {"word": "art", "name": "painter"})["ok"]
    assert feature.launch("art") == "Opened Painter."
    assert started[0]["name"] == "Painter"
    launch = next(tool for tool in feature.tools() if tool.name == "launch_app")
    assert launch.risk.name == "HIGH"
    found = app._hub.features["search"].results("painter")
    assert found["Programs"][0][0] == "Painter"
    search = app._hub.features["search"].tools()[0]
    assert "Painter" in asyncio.run(search.run({"query": "painter"}))


def test_search_also_finds_what_memo_remembers():
    app = Controller()
    app.add_fact("اسم گربه من پشمک است")
    found = app._hub.features["search"].results("گربه")
    assert found["Memory"][0][0].endswith("پشمک است")
