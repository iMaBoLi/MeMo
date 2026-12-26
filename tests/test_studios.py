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
