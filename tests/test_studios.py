import asyncio
from pathlib import Path

import pytest

from memo.controller import Controller
from memo.features import docmodel

PERSIAN = ("# گزارش\n\nسلام دنیا، contact a@b.com 2026-01-02\n\n- یک\n- دو\n\n"
           "| a | b |\n|--|--|\n| x | 2 |\n")


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    return tmp_path


@pytest.fixture
def features(home):
    return Controller()._hub.features


def use(feature, action, **args):
    result = feature.run(action, args)
    assert result["ok"], result
    return result


def call(features, name, **args):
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

