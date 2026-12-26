"""Git and project manager. Pushing and pulling always ask the user first."""

from pathlib import Path

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    item,
    items,
    note,
    text,
)
from memo.features.common import folder, program, run
from memo.features.textactions import DATA_RULE
from memo.tools.base import Args, Risk, Tool, obj

# A repository's own settings must not start programs just because it is looked at.
SAFE = ("-c", "core.fsmonitor=false", "-c", "core.pager=cat", "-c", "diff.external=",
        "-c", "core.hooksPath=/dev/null", "-c", "core.quotepath=false")


def git(repo: Path, *args: str, seconds: float = 60, hooks: bool = False) -> str:
    safe = SAFE if not hooks else SAFE[:6]
    code, output = run([program("git"), *safe, *args], seconds, repo)
    if code:
        raise FeatureError(output[-500:] or "Git failed.")
    return output


def ref(name) -> str:
    """A branch or commit name that cannot be read as an option."""
    name = str(name or "").strip()
    if not name or name.startswith("-") or any(c in name for c in " ~^:?*[\\") or ".." in name:
        raise FeatureError("That is not a valid name.")
    return name


def status(repo: Path) -> dict:
    lines = git(repo, "status", "--porcelain=v1", "--branch").splitlines()
    head = lines[0].removeprefix("## ") if lines else ""
    changed = [(line[:2], line[3:].strip('"')) for line in lines[1:]]
    return {"branch": head.split("...")[0], "tracking": head, "changed": changed}


def suggest_message(changed: list[tuple[str, str]]) -> str:
    """A commit message from the list of files, when no model is at hand."""
    if not changed:
        return ""
    kinds = {c.strip()[:1] for c, _ in changed}
    verb = {("A",): "Add", ("?",): "Add", ("D",): "Remove", ("R",): "Rename"}.get(
        tuple(kinds), "Update")
    names = [Path(name).name for _, name in changed]
    more = f" and {len(names) - 3} more" if len(names) > 3 else ""
    return f"{verb} {', '.join(names[:3])}{more}"


class GitManager(Feature):
    id = "git"
    title = "Git and projects"
    summary = "Status, differences, branches, commits and remotes of your repositories"
    group = "Studios"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.repo: Path | None = None
        self.result = self.message = ""

    def repos(self):
        return self.store([], "git_repos")

    def open(self, value) -> None:
        path = folder(value)
        top = Path(git(path, "rev-parse", "--show-toplevel")).resolve()
        self.repo, self.result, self.message = folder(str(top)), "", ""
        kept = [str(top), *[r for r in self.repos().load() if r != str(top)]][:30]
        self.repos().save(kept)

    def need(self) -> Path:
        if not self.repo:
            raise FeatureError("Choose a repository first.")
        return self.repo

    def ahead_behind(self) -> str:
        try:
            left, right = git(self.need(), "rev-list", "--left-right", "--count",
                              "@{upstream}...HEAD").split()
        except FeatureError:
            return "This branch has no remote."
        return f"{right} commits to push, {left} to pull (as of the last fetch)."

    def commit(self, message: str, names: list[str] | None = None) -> str:
        repo = self.need()
        if not message.strip():
            raise FeatureError("Write a commit message.")
        git(repo, "add", "--", *names) if names else git(repo, "add", "-A")
        git(repo, "commit", "-m", message.strip(), hooks=True, seconds=300)
        return "Committed."

    def tools(self) -> list[Tool]:
        async def git_info(args: Args) -> str:
            self.open(args["folder"])
            state = status(self.repo)
            files = "\n".join(f"{c} {n}" for c, n in state["changed"][:60]) or "clean"
            log = git(self.repo, "log", "--oneline", "-10") if _has_commits(self.repo) else ""
            return f"{state['tracking']}\n{files}\n{self.ahead_behind()}\n{log}"

        async def git_commit(args: Args) -> str:
            self.open(args["folder"])
            return self.commit(args["message"])

        async def git_sync(args: Args) -> str:
            self.open(args["folder"])
            if args["way"] == "push":
                return git(self.repo, "push", seconds=300, hooks=True) or "Pushed."
            return git(self.repo, "pull", "--ff-only", seconds=300) or "Pulled."

        return [
            Tool("git_info", "Branch, changed files, recent commits of a Git repository.",
                 obj(["folder"], folder={"type": "string"}), Risk.LOW, git_info),
            Tool("git_commit", "Commit every change of a repository with a message.",
                 obj(["folder", "message"], folder={"type": "string"},
                     message={"type": "string"}), Risk.HIGH, git_commit),
            Tool("git_sync", "Push or pull (fast-forward only) a repository.",
                 obj(["folder", "way"], folder={"type": "string"},
                     way={"type": "string", "enum": ["push", "pull"]}), Risk.HIGH, git_sync),
        ]

    def page(self):
        known = [r for r in self.repos().load() if Path(r, ".git").exists()]
        blocks = [form("load", "Open repository", field("folder", "Folder", "folder"))]
        blocks.append(items(
            [item(Path(r).name, r, button("Open", "switch_repo", path=r),
                  button("Remove", "drop", path=r)) for r in known],
            "No repositories yet."))
        if not self.repo:
            return blocks
        state = status(self.repo)
        branches = git(self.repo, "branch", "--format=%(refname:short)").splitlines()
        commits = []
        if _has_commits(self.repo):
            commits = git(self.repo, "log", "--format=%h%x09%s%x09%an%x09%ad", "--date=short",
                          "-30").splitlines()
        hashes = [c.split("\t")[0] for c in commits]
        blocks += [
            text(f"{self.repo.name}  ·  {state['tracking']}\n{self.ahead_behind()}"),
            items([item(name, code, button("Differences", "diff", name=name))
                   for code, name in state["changed"][:100]], "No changes."),
            buttons(button("Suggest message", "suggest"),
                    button("Fetch", "fetch"),
                    button("Pull", "pull", "Pull from the remote?"),
                    button("Push", "push", "Push to the remote?")),
            form("commit_all", "Commit", field("message", "Message", "text", self.message)),
            form("branch", "New branch", field("name", "Branch name", "text")),
        ]
        if branches:
            blocks.append(form("checkout", "Switch",
                               field("name", "Branch", "select", state["branch"], branches)))
        if len(hashes) > 1:
            blocks.append(form("compare", "Compare",
                               field("old", "Older commit", "select", hashes[1], hashes),
                               field("new", "Newer commit", "select", hashes[0], hashes)))
        blocks.append(items([item(c.split("\t")[1], " · ".join(
            [c.split("\t")[0], *c.split("\t")[2:]])) for c in commits], "No commits yet."))
        if self.result:
            blocks.append(text(self.result))
        blocks.append(note("Push and pull happen only when you confirm them."))
        return blocks

    def act_load(self, args):
        self.open(args.get("folder"))

    def act_switch_repo(self, args):
        self.open(args.get("path"))

    def act_drop(self, args):
        self.repos().save([r for r in self.repos().load() if r != args.get("path")])

    def act_diff(self, args):
        repo, name = self.need(), str(args.get("name", "")).split(" -> ")[-1]
        base = ("HEAD",) if _has_commits(repo) else ()
        found = git(repo, "diff", "--no-ext-diff", "--no-textconv", *base, "--", name)
        self.result = found[:20000] or "A new file that Git does not track yet."

    def act_suggest(self, _):
        repo = self.need()
        changed = status(repo)["changed"]
        if not changed:
            raise FeatureError("There is nothing to commit.")
        self.message = suggest_message(changed)
        try:
            diff = git(repo, "diff", "--no-ext-diff", "--no-textconv", "HEAD")[:8000]
            self.message = self.hub.ask(
                "Write a one-line Git commit message for these changes. " + DATA_RULE,
                diff or self.message).splitlines()[0][:100] or self.message
        except (FeatureError, IndexError):
            pass

    def act_commit_all(self, args):
        message = self.commit(str(args.get("message", "")))
        self.message = ""
        return message

    def act_branch(self, args):
        git(self.need(), "switch", "-c", ref(args.get("name")))

    def act_checkout(self, args):
        git(self.need(), "switch", ref(args.get("name")))

    def act_compare(self, args):
        self.result = git(self.need(), "diff", "--no-ext-diff", "--no-textconv", "--stat", "-p",
                          ref(args.get("old")), ref(args.get("new")))[:20000] or "No differences."

    def act_fetch(self, _):
        git(self.need(), "fetch", "--all", seconds=300)

    def act_pull(self, _):
        self.result = git(self.need(), "pull", "--ff-only", seconds=300)

    def act_push(self, _):
        self.result = git(self.need(), "push", seconds=300, hooks=True) or "Pushed."


def _has_commits(repo: Path) -> bool:
    return not run([program("git"), "rev-parse", "--verify", "-q", "HEAD"], 30, repo)[0]
