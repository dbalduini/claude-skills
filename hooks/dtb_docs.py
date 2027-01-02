"""Find a repository's dtb docs under ~/.dtb and say how far behind its HEAD they are.

The docs live outside the repository, in ~/.dtb/repos/<owner>/<repo>/, keyed by the path of the
`origin` remote, so every checkout and worktree of a repository shares them. This script only
reads: it never writes the docs, never runs a sync and never fails a session.

Commands:
    path           print the docs folder of the repository in the current directory
    status         print how many commits touched each unit since the docs were written
    workspace      print the workspace (from ~/.dtb/workspaces.toml) whose roots hold the checkout
    session-start  print the lines the SessionStart hook adds to the session's context
"""

from __future__ import annotations

import fnmatch
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

HOME = Path(os.environ.get("DTB_HOME", Path.home() / ".dtb"))
PLUGIN = Path(__file__).resolve().parent.parent
FILES = ("ARCHITECTURE.md", "DOMAIN.md", "CODESTYLE.md", "CARD.md")
BASED_ON = re.compile(r"<!-- dtb: based on ([0-9a-f]{7,40}) -->")
UNIT = re.compile(r"<!-- dtb: unit (\S+) based on ([0-9a-f]{7,40}) -->")
FOCUS = re.compile(r"<!-- dtb: focus ([^>]*?) -->")
WORKSPACE = re.compile(r"<!-- dtb: workspace ([\w.-]+) -->")
PRESET = re.compile(r"presets/codestyle/([\w-]+\.md)")
SCP = re.compile(r"^[\w.-]+@[\w.-]+:(.+)$")


class NoRepository(Exception):
    """The current directory is not in a checkout with an `origin` remote."""


def _git(*args: str, cwd: Path | None = None) -> str:
    done = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=False, timeout=10
    )
    if done.returncode != 0:
        raise NoRepository(done.stderr.strip() or f"git {args[0]} failed")
    return done.stdout.strip()


def slug(url: str) -> str:
    """The `<owner>/<repo>` of a remote URL (more segments on hosts with groups)."""
    found = SCP.match(url)
    path = found.group(1) if found else urlparse(url).path
    parts = [part for part in path.strip("/").removesuffix(".git").split("/") if part]
    if len(parts) < 2 or any(part in {".", ".."} for part in parts):
        raise NoRepository(f"cannot read owner/repo from {url}")
    return "/".join(parts)


def docs_dir(cwd: Path | None = None) -> Path:
    return HOME / "repos" / slug(_git("remote", "get-url", "origin", cwd=cwd))


def _is_commit(commit: str, cwd: Path | None) -> bool:
    try:
        _git("cat-file", "-e", f"{commit}^{{commit}}", cwd=cwd)
    except NoRepository:
        return False
    return True


def _behind(commit: str, path: str | None, cwd: Path | None) -> int | None:
    if not _is_commit(commit, cwd):
        return None
    args = ["rev-list", "--count", f"{commit}..HEAD"]
    if path is not None:
        args += ["--", path]
    return int(_git(*args, cwd=cwd))


def _commits(count: int) -> str:
    return f"{count} commit" if count == 1 else f"{count} commits"


def _units(count: int) -> str:
    return f"{count} other unit changed" if count == 1 else f"{count} other units changed"


def _read(folder: Path, name: str) -> str:
    file = folder / name
    return file.read_text(encoding="utf-8") if file.is_file() else ""


def status(folder: Path, cwd: Path | None = None) -> list[str]:
    """One line per focus unit that is behind, one for the other units, or one for the repo."""
    units = UNIT.findall(_read(folder, "ARCHITECTURE.md"))
    focus_line = FOCUS.search(_read(folder, "CARD.md"))
    focus = set(focus_line.group(1).split()) if focus_line else set()
    if not units:
        based = BASED_ON.search(_read(folder, "ARCHITECTURE.md"))
        if based is None:
            return ["the docs have no `based on` line: they may be out of date"]
        behind = _behind(based.group(1), None, cwd)
        if behind is None:
            return [f"{based.group(1)[:7]} is not in this history: the docs may be out of date"]
        return (
            [f"HEAD is {_commits(behind)} ahead of the docs ({based.group(1)[:7]})"]
            if behind
            else []
        )
    lines: list[str] = []
    others = 0
    unknown = 0
    for path, commit in units:
        behind = _behind(commit, path, cwd)
        if behind is None:
            unknown += 1
        elif behind and (path in focus or not focus):
            lines.append(f"{path}: {_commits(behind)} since the docs")
        elif behind:
            others += 1
    if others:
        lines.append(_units(others))
    if unknown:
        lines.append(f"{unknown} units were written at commits not in this history")
    return lines


def workspace(top: Path) -> str | None:
    """The workspace of ~/.dtb/workspaces.toml with a root that holds `top`, if any."""
    config = HOME / "workspaces.toml"
    if not config.is_file():
        return None
    # Python 3.11+, and only here: the hook itself runs on older ones.
    import tomllib

    with config.open("rb") as file:
        table = tomllib.load(file)
    for name, settings in table.items():
        for root in settings.get("roots", []):
            pattern = str(Path(root).expanduser())
            if fnmatch.fnmatch(str(top), pattern) or top == Path(pattern):
                return name
    return None


def session_start(cwd: Path | None = None) -> list[str]:
    try:
        top = Path(_git("rev-parse", "--show-toplevel", cwd=cwd))
        folder = docs_dir(cwd)
    except NoRepository:
        return []
    if not folder.is_dir():
        if (top / ".dtb").is_dir():
            return [
                "This repository has dtb docs in `.dtb/`, the old layout inside the repository.",
                "The user moves them to ~/.dtb with /dtb:init.",
            ]
        return []
    present = [name for name in FILES if (folder / name).is_file()]
    lines = [
        f"This repository's dtb docs are outside it, in {folder}/: {', '.join(present)}.",
        (
            "ARCHITECTURE.md: units, layers, integrations, where to change, flows, invariants. "
            "DOMAIN.md: vocabulary, models, lifecycle, rules. "
            "CARD.md: what it exposes and consumes. Read the one the task needs."
        ),
    ]
    presets = sorted(set(PRESET.findall(_read(folder, "CODESTYLE.md"))))
    found = [PLUGIN / "presets" / "codestyle" / name for name in presets]
    if found := [str(path) for path in found if path.is_file()]:
        lines.append(f"Code style: CODESTYLE.md, on top of the presets {', '.join(found)}.")
    named = WORKSPACE.search(_read(folder, "CARD.md"))
    if named and (atlas := HOME / f"{named.group(1)}.map.md").is_file():
        lines.append(f"How this repository connects to the others: {atlas}.")
    lines.append(
        "Your own notes are for what the code and these docs don't show (pitfalls, decisions, "
        "preferences): don't copy the docs into them."
    )
    if behind := status(folder, cwd):
        lines.append(
            f"Out of date: {'; '.join(behind)}. Check the code before relying on them. "
            "Only the user updates them, with /dtb:sync."
        )
    return lines


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else ""
    if command == "session-start":
        try:
            lines = session_start()
        except Exception:  # noqa: BLE001 - a hook must never break a session
            return 0
        print("\n".join(lines))
        return 0
    try:
        if command == "path":
            print(docs_dir())
        elif command == "status":
            print("\n".join(status(docs_dir())) or "up to date")
        elif command == "workspace":
            print(workspace(Path(_git("rev-parse", "--show-toplevel"))) or "")
        else:
            print(__doc__, file=sys.stderr)
            return 2
    except NoRepository as error:
        print(f"dtb_docs: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
