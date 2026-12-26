"""Document studio: make, edit, convert, compare and summarize documents on this computer."""

import difflib
import re
from pathlib import Path

from memo.features import docmodel
from memo.features.base import Feature, FeatureError, button, buttons, field, form, note, text
from memo.features.common import source, target, unfenced
from memo.features.textactions import DATA_RULE
from memo.tools import files
from memo.tools.base import Args, Risk, Tool, obj

FORMATS = ["docx", "pdf", "md", "txt", "html"]
FORMAT_PROMPT = (
    "Turn the text into a well-structured professional document in Markdown: headings, lists "
    "and tables where they help. Keep its language and every fact. " + DATA_RULE)


def facts(blocks) -> str:
    """What can be taken out of a document without a model."""
    body = docmodel.markdown(blocks)
    found = []
    for title, pattern in (
        ("Email addresses", r"[\w.+-]+@[\w-]+\.[\w.]+"),
        ("Links", r"https?://[^\s|)\]]+"),
        ("Dates", r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b|\b\d{1,2}[-/]\d{1,2}[-/]\d{4}\b"),
    ):
        if every := sorted(set(re.findall(pattern, body))):
            found.append(f"{title}: {', '.join(every[:40])}")
    outline = [f"{'  ' * (int(k[1]) - 1)}- {v}" for k, v in blocks if k[0] == "h"]
    if outline:
        found.append("Headings:\n" + "\n".join(outline[:60]))
    words = len(re.findall(r"\w+", body))
    found.append(f"Words: {words}")
    return "\n".join(found)


def compare(old: Path, new: Path) -> str:
    before, after = (docmodel.markdown(docmodel.read(p)).splitlines() for p in (old, new))
    return "\n".join(difflib.unified_diff(before, after, old.name, new.name, lineterm="",
                                          n=1)) or "No differences."


class Documents(Feature):
    id = "documents"
    title = "Document studio"
    summary = "Make, convert and compare Word, PDF and Markdown files"
    group = "Studios"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.draft = ""
        self.options = {"toc": False, "header": "", "footer": ""}

    def create(self, content: str, path: Path) -> Path:
        docmodel.write(docmodel.parse(content), path, **self.options)
        return path

    def convert(self, path: Path, kind: str, output: str = "") -> Path:
        if kind not in FORMATS:
            raise FeatureError("Choose a format.")
        made = target(output, path.with_suffix(f".{kind}"))
        docmodel.write(docmodel.read(path), made)
        return made

    def tools(self) -> list[Tool]:
        async def create_document(args: Args) -> str:
            path = target(args["path"], Path.home() / "document.docx")
            if path.suffix.lower() not in docmodel.KINDS:
                raise FeatureError("The name must end in .docx, .pdf, .md, .txt or .html.")
            docmodel.write(docmodel.parse(args["content"]), path,
                           toc=args.get("toc", False), header=args.get("header", ""),
                           footer=args.get("footer", ""))
            return f"Saved {path}."

        async def convert_document(args: Args) -> str:
            return f"Saved {self.convert(source(args['path'], docmodel.KINDS), args['to'])}."

        async def compare_documents(args: Args) -> str:
            return compare(source(args["old"]), source(args["new"]))[:4000]

        return [
            Tool("create_document",
                 "Write a new Word, PDF, Markdown, text or HTML document from Markdown. The "
                 "format follows the file name. An existing file is never replaced.",
                 obj(["path", "content"], path={"type": "string"}, content={"type": "string"},
                     toc={"type": "boolean"}, header={"type": "string"},
                     footer={"type": "string"}),
                 Risk.MEDIUM, create_document),
            Tool("convert_document", "Convert a document to another format, on this computer.",
                 obj(["path", "to"], path={"type": "string"},
                     to={"type": "string", "enum": FORMATS}), Risk.MEDIUM, convert_document),
            Tool("compare_documents", "Show what changed between two documents.",
                 obj(["old", "new"], old={"type": "string"}, new={"type": "string"}),
                 Risk.LOW, compare_documents),
        ]

    def page(self):
        blocks = [
            form("draft", "Preview",
                 field("content", "Text (Markdown)", "textarea", self.draft),
                 field("toc", "Table of contents", "check", self.options["toc"]),
                 field("header", "Header", "text", self.options["header"]),
                 field("footer", "Footer", "text", self.options["footer"])),
            buttons(button("Format automatically", "format"),
                    button("Improve with the model", "improve")),
            form("save", "Save document", field("path", "File name", "text", "document.docx")),
            form("open", "Open for editing", field("path", "Document", "file")),
            form("convert", "Convert", field("path", "Document", "file"),
                 field("to", "Format", "select", "pdf", FORMATS)),
            form("compare", "Compare", field("old", "Older version", "file"),
                 field("new", "Newer version", "file")),
            form("extract", "Extract and summarize", field("path", "Document", "file"),
                 field("model", "Summary by the model", "check", False)),
            note("Nothing is saved until you press Save document. Existing files are kept."),
        ]
        if self.draft:
            blocks.append(text(docmodel.markdown(docmodel.parse(self.draft))))
        return blocks

    def act_draft(self, args):
        self.draft = str(args.get("content", ""))
        self.options = {"toc": args.get("toc") is True, "header": str(args.get("header", "")),
                        "footer": str(args.get("footer", ""))}

    def _need_draft(self) -> None:
        if not self.draft.strip():
            raise FeatureError("Write or open a text first.")

    def act_format(self, _):
        self._need_draft()
        self.draft = docmodel.structure(self.draft)

    def act_improve(self, _):
        self._need_draft()
        self.draft = unfenced(self.hub.ask(FORMAT_PROMPT, self.draft[:12000])) or self.draft

    def act_save(self, args):
        self._need_draft()
        path = target(args.get("path"), Path.home() / "document.docx")
        if path.suffix.lower() not in docmodel.KINDS:
            raise FeatureError("The name must end in .docx, .pdf, .md, .txt or .html.")
        self.create(self.draft, path)
        return {"message": "Saved.", "output": str(path)}

    def act_open(self, args):
        self.draft = docmodel.markdown(docmodel.read(source(args.get("path"), docmodel.KINDS)))

    def act_convert(self, args):
        made = self.convert(source(args.get("path"), docmodel.KINDS), str(args.get("to")))
        return {"message": "Saved.", "output": str(made)}

    def act_compare(self, args):
        return {"output": compare(source(args.get("old")), source(args.get("new")))}

    def act_extract(self, args):
        path = files.resolve(str(args.get("path", "")))
        blocks = docmodel.read(source(path, docmodel.KINDS))
        found = facts(blocks)
        if args.get("model") is True:
            summary = self.hub.ask("Summarize the document briefly in its own language. "
                                   + DATA_RULE, docmodel.markdown(blocks)[:12000])
            found = f"{summary}\n\n{found}"
        return {"output": found}
