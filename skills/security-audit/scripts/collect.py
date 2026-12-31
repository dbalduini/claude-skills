"""Gather what a repository published beyond its current tree, as text files the audit can read.

Usage:
    collect.py history --repo REPO --out DIR [--mirror MIRROR ...]
    collect.py github --repo OWNER/NAME --out DIR

`history` writes every commit's message and patch, in chunks small enough for the auditors'
tools: the commits of every ref of each MIRROR (a `git clone --mirror`, which on GitHub also
holds the head of every pull request, merged, closed or open) and of REPO, plus what only REPO
still holds: stashes, reflog entries (amended or reset commits) and unreachable commits and
blobs. Each commit starts with a `commit <sha> <author> | <committer> <date>` line, so a hit can be traced
back to its commit by the nearest such line above it.

`github` writes, through `gh`, the texts the repository published on GitHub: its description,
pull requests, issues, their comments, review comments, commit comments and releases.

Both print one summary line. DIR must be inside the disposable worktree, so that the secret
scan and the redaction that follow cover these files too.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

CHUNK_BYTES = 1_500_000  # under the auditors' 2 MB file limit
MAX_BYTES = 40_000_000
FORMAT = "--format=commit %H %an <%ae> | %cn <%ce> %aI%n%B"
GITHUB = {
    "repository": "repos/{r}",
    "pulls": "repos/{r}/pulls?state=all&per_page=100",
    "issues": "repos/{r}/issues?state=all&per_page=100",
    "issue-comments": "repos/{r}/issues/comments?per_page=100",
    "review-comments": "repos/{r}/pulls/comments?per_page=100",
    "commit-comments": "repos/{r}/comments?per_page=100",
    "releases": "repos/{r}/releases?per_page=100",
}
FIELDS = ("html_url", "title", "name", "tag_name", "description", "homepage", "body", "path")


def git(repo: Path, *args: str, stdin: str | None = None) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        input=stdin,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    ).stdout


class Chunks:
    """Writes text to DIR/<prefix>-0001.patch, ... with at most CHUNK_BYTES per file."""

    def __init__(self, out: Path, prefix: str) -> None:
        self.out, self.prefix = out, prefix
        self.index, self.size, self.total, self.cut = 0, 0, 0, False
        self.file = None
        out.mkdir(parents=True, exist_ok=True)

    def write(self, text: str) -> None:
        for line in text.splitlines(keepends=True):
            size = len(line.encode("utf-8", errors="replace"))
            if self.total + size > MAX_BYTES:
                self.cut = True
                return
            if self.file is None or self.size + size > CHUNK_BYTES:
                self.next()
            self.file.write(line)
            self.size += size
            self.total += size

    def next(self) -> None:
        if self.file:
            self.file.close()
        self.index += 1
        self.size = 0
        path = self.out / f"{self.prefix}-{self.index:04d}.patch"
        self.file = path.open("w", encoding="utf-8", errors="replace")

    def close(self) -> None:
        if self.file:
            self.file.close()


def commits(repo: Path, *args: str) -> set[str]:
    return set(git(repo, "rev-list", *args).split())


def history(args: argparse.Namespace) -> int:
    repo = Path(args.repo)
    chunks = Chunks(Path(args.out), "history")
    seen: set[str] = set()
    for mirror in [Path(m) for m in args.mirror or []]:
        chunks.write(f"# source: mirror {mirror.name}\n")
        chunks.write(git(mirror, "log", "--all", "-p", FORMAT))
        seen |= commits(mirror, "--all")
    local = commits(repo, "--all")
    reflog = set(git(repo, "log", "-g", "--all", "--format=%H").split())
    fsck = git(repo, "fsck", "--unreachable", "--no-reflogs", "--no-progress").split("\n")
    unreachable = {line.split()[2] for line in fsck if line.startswith("unreachable commit")}
    blobs = [line.split()[2] for line in fsck if line.startswith("unreachable blob")]
    extra = sorted((local | reflog | unreachable) - seen)
    if extra:
        chunks.write("# source: local refs, stashes, reflog and unreachable commits\n")
        chunks.write(
            git(repo, "log", "-p", "--no-walk=unsorted", "--stdin", FORMAT, stdin="\n".join(extra))
        )
    stashes = git(repo, "stash", "list", "--format=%H").split()
    for stash in stashes:
        # A stash is a merge: its change is against the first parent, its untracked files in ^3.
        chunks.write(f"# source: stash {stash}\n")
        chunks.write(git(repo, "show", "-p", "--diff-merges=first-parent", FORMAT, stash))
        chunks.write(
            git(repo, "show", "-p", "--format=# untracked files of the stash", f"{stash}^3")
        )
    for blob in blobs:
        chunks.write(f"# source: unreachable blob {blob}\n")
        chunks.write(git(repo, "cat-file", "-p", blob) + "\n")
    chunks.close()
    print(
        f"{len(seen | set(extra))} commits ({len(extra)} local-only, reflog or unreachable),"
        f" {len(stashes)} stashes, {len(blobs)} unreachable blobs, {chunks.total} bytes in {chunks.index} files"
        + (f"; CUT at {MAX_BYTES // 1_000_000} MB" if chunks.cut else "")
    )
    return 0


def github(args: argparse.Namespace) -> int:
    chunks = Chunks(Path(args.out), "github")
    counts = []
    for name, endpoint in GITHUB.items():
        found = subprocess.run(
            ["gh", "api", "--paginate", "--slurp", endpoint.format(r=args.repo)],
            capture_output=True,
            text=True,
            check=False,
        )
        if found.returncode != 0:
            counts.append(f"{name} NOT RUN: {found.stderr.strip()[:120]}")
            continue
        pages = json.loads(found.stdout or "[]")
        items = [i for page in pages for i in (page if isinstance(page, list) else [page])]
        for item in items:
            author = (item.get("user") or item.get("owner") or {}).get("login", "")
            chunks.write(f"## {name} · {author}\n")
            for field in FIELDS:
                if item.get(field):
                    chunks.write(f"{field}: {item[field]}\n")
            chunks.write("\n")
        counts.append(f"{name} {len(items)}")
    chunks.close()
    print(", ".join(counts))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    history_parser = commands.add_parser("history")
    history_parser.add_argument("--repo", required=True, help="The audited repository.")
    history_parser.add_argument("--mirror", action="append", help="A `git clone --mirror`.")
    history_parser.add_argument("--out", required=True)
    github_parser = commands.add_parser("github")
    github_parser.add_argument("--repo", required=True, help="OWNER/NAME on GitHub.")
    github_parser.add_argument("--out", required=True)
    args = parser.parse_args()
    return history(args) if args.command == "history" else github(args)


if __name__ == "__main__":
    sys.exit(main())
