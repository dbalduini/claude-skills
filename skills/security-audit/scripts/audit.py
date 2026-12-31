"""Do the mechanical part of a security audit, with git, gh and rg only, and clean up after it.

Usage:
    audit.py prepare --repo REPO --work WORK [--no-github] [--watchlist FILE]
    audit.py clean --repo REPO --work WORK

`prepare`, in order:

1. A disposable worktree at HEAD, WORK/tree: only tracked files, the checkout untouched.
2. A mirror of each remote (on GitHub it holds every pull request's head) and its wiki.
3. WORK/tree/.audit/history/: every commit's message and patch, of the mirrors and of REPO,
   plus what only REPO holds: stashes with their untracked files, reflog, unreachable commits
   and blobs. Each commit starts with `commit <sha> <author> | <committer> <date>`.
4. WORK/tree/.audit/github/: the repository's GitHub texts (description, pull requests,
   issues, every kind of comment, releases), unless --no-github.
5. Every secret of a known shape, in the tree and .audit/, replaced by REDACTED: nothing that
   reads WORK/tree afterwards sees one. They are listed masked (`ghp_…(40)`).
6. The watchlist (default ${XDG_CONFIG_HOME:-~/.config}/dtb/security-audit.md, `## User` and
   `## Agents`, one term per line), plus the git identity, the gh login and the username forms
   of each name, searched over the redacted tree and .audit/; and every commit author.
7. On GitHub: the security features, the CI scans and Dependabot, and the open alerts
   (never a secret's value).
8. WORK/context.md, the auditors' context: inventory, hot spots, what .audit/ holds, and the
   Security section of the presets' principles. The watchlist and the findings stay out.

It writes WORK/local.md, everything the orchestrator needs, secrets masked, and prints its
path. The watchlist's terms stay in WORK, outside the tree the auditors read.
"""

import argparse
import bisect
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[3]
PRINCIPLES = PLUGIN / "presets" / "codestyle" / "principles.md"
CHUNK_BYTES = 1_500_000  # under the auditors' 2 MB file limit
MAX_BYTES = 40_000_000
MAX_FILE_BYTES = 5_000_000
MAX_LISTED = 300
FORMAT = "--format=commit %H %an <%ae> | %cn <%ce> %aI%n%B"
COMMIT = re.compile(r"^commit (\S+) (.*) \| (.*) (\S+)$")
GITHUB_URL = re.compile(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?/?$")
NO_PROMPT = os.environ | {"GIT_TERMINAL_PROMPT": "0"}

SECRET_NAMES = (".env*", "*.pem", "*.key", "id_rsa*", "*.p12", "*.pfx", "*.jks", "*.keystore")
SECRET_NAMES += ("credentials*.json",)
MANIFESTS = (
    "package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "pyproject.toml",
    "uv.lock", "poetry.lock", "requirements*.txt", "Pipfile.lock", "Cargo.toml", "Cargo.lock",
    "go.mod", "go.sum", "Gemfile", "Gemfile.lock", "pom.xml", "build.gradle*", "composer.json",
    "composer.lock", "Dockerfile*",
)  # fmt: skip
HOT_SPOTS = (
    "*.json", "*.yaml", "*.yml", "*.toml", "*.ini", "*.cfg", "*.conf", "*.properties",
    "docker-compose*", "*.ipynb", "*.log", "*.sql", "*.csv", "*.sh", "Makefile",
    "CLAUDE.md", "AGENTS.md", ".claude/*", ".cursor/*", ".opencode/*", "*memory*", "*transcript*",
    ".github/*", "*fixture*", "*sample*", "*example*", "*seed*", "*dump*",
)  # fmt: skip
CI_SCANS = {"secrets": "gitleaks", "dependencies": "osv-scanner", "workflows": "zizmor"}
CI_SCANS |= {"code": "semgrep"}
GITHUB_TEXTS = {
    "repository": "repos/{r}",
    "pulls": "repos/{r}/pulls?state=all&per_page=100",
    "issues": "repos/{r}/issues?state=all&per_page=100",
    "issue-comments": "repos/{r}/issues/comments?per_page=100",
    "review-comments": "repos/{r}/pulls/comments?per_page=100",
    "commit-comments": "repos/{r}/comments?per_page=100",
    "releases": "repos/{r}/releases?per_page=100",
}
TEXT_FIELDS = ("html_url", "title", "name", "tag_name", "description", "homepage", "body", "path")
ALERTS = {
    "dependabot": (
        "repos/{r}/dependabot/alerts?state=open&per_page=100",
        lambda a: [
            a["security_advisory"]["severity"],
            a["dependency"]["package"]["name"],
            a["security_advisory"]["ghsa_id"],
            a["html_url"],
        ],
    ),
    "code scanning": (
        "repos/{r}/code-scanning/alerts?state=open&per_page=100",
        lambda a: [
            a["rule"].get("security_severity_level") or a["rule"].get("severity"),
            a["tool"]["name"],
            a["most_recent_instance"]["location"]["path"],
            a["html_url"],
        ],
    ),
    "secret scanning": (  # the alert carries the secret: only its type and link are kept
        "repos/{r}/secret-scanning/alerts?state=open&per_page=100",
        lambda a: [a["secret_type_display_name"], a["html_url"]],
    ),
}

PLACEHOLDER = "REDACTED"
CONTEXT_TODO = (
    "<What the repository is (README), its stack, its entry points, the language to write in.>"
)
# Each shape's `secret` group is what gets replaced. An assignment whose value is a call, an
# index or a dotted name (`os.environ.get(...)`, `settings.db.password`) is code, not a secret.
SHAPES = {
    "url-credentials": r"[a-z][a-z0-9+.-]*://[^/\s:@'\"]+:(?P<secret>[^@\s'\"/]{3,})@",
    "assignment": (
        r"(?i)(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key)(?:[_-][\w-]*)?"
        r"[\"']?\s*[:=]\s*[\"']?(?P<secret>[^\s\"'#,;()\[\]{}$<>%`]{6,})(?![(\[.\w])"
    ),
    "github": r"(?P<secret>\bgh[pousr]_[A-Za-z0-9]{30,})",
    "slack": r"(?P<secret>\bxox[abeoprs]-[A-Za-z0-9-]{10,})",
    "aws": r"(?P<secret>\b(?:AKIA|ASIA)[0-9A-Z]{16})",
    "stripe": r"(?P<secret>\b[rs]k_(?:live|test)_[A-Za-z0-9]{10,})",
    "sk-key": r"(?P<secret>\bsk-[A-Za-z0-9_-]{20,})",
    "private-key": (
        r"(?s)(?P<secret>-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----)"
    ),
}
PATTERNS = {name: re.compile(pattern) for name, pattern in SHAPES.items()}
CODE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+")


def run(*command: str, cwd: Path | None = None, stdin: str | None = None, timeout: int = 900):
    return subprocess.run(
        command,
        cwd=cwd,
        input=stdin,
        capture_output=True,
        text=True,
        errors="replace",
        env=NO_PROMPT,
        timeout=timeout,
        check=False,
    )


def git(repo: Path, *args: str, stdin: str | None = None) -> str:
    return run("git", "-C", str(repo), *args, stdin=stdin).stdout


def mask(secret: str) -> str:
    return f"{secret[:4]}…({len(secret)})"


def matches(name: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatch(name, p) or fnmatch.fnmatch(Path(name).name, p) for p in patterns)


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


# --- 2. Mirrors -------------------------------------------------------------------------


def mirrors(repo: Path, work: Path, not_run: list[str]) -> tuple[list[Path], str | None]:
    """Clones each remote and its wiki; returns the clones and the GitHub OWNER/NAME."""
    clones, slug = [], None
    for remote in git(repo, "remote").split():
        url = git(repo, "remote", "get-url", remote).strip()
        if found := GITHUB_URL.search(url):
            slug = slug or f"{found[1]}/{found[2]}"
        targets = [(remote, url)]
        wiki = re.sub(r"(\.git)?/?$", ".wiki.git", url, count=1)
        if run("git", "ls-remote", "--heads", wiki, timeout=60).returncode == 0:
            targets.append((f"{remote}-wiki", wiki))
        for name, source in targets:
            target = work / "mirrors" / f"{name}.git"
            cloned = run("git", "clone", "-q", "--mirror", source, str(target))
            if cloned.returncode == 0:
                clones.append(target)
            else:
                not_run.append(f"mirror of `{name}`: {cloned.stderr.strip()[:200]}")
    if not clones:
        not_run.append("mirrors: no remote could be cloned; only the local refs are covered")
    return clones, slug


# --- 3. History -------------------------------------------------------------------------


def history(repo: Path, clones: list[Path], out: Path) -> dict:
    chunks = Chunks(out, "history")
    seen: set[str] = set()
    pulls = 0
    for clone in clones:
        chunks.write(f"# source: mirror {clone.name}\n")
        chunks.write(git(clone, "log", "--all", "-p", FORMAT))
        seen |= set(git(clone, "rev-list", "--all").split())
        pulls += len(git(clone, "for-each-ref", "refs/pull/*/head").splitlines())
    local = set(git(repo, "rev-list", "--all").split())
    reflog = set(git(repo, "log", "-g", "--all", "--format=%H").split())
    fsck = git(repo, "fsck", "--unreachable", "--no-reflogs", "--no-progress").splitlines()
    unreachable = {line.split()[2] for line in fsck if line.startswith("unreachable commit")}
    blobs = [line.split()[2] for line in fsck if line.startswith("unreachable blob")]
    extra = sorted((local | reflog | unreachable) - seen)
    if extra:
        chunks.write("# source: local refs, reflog and unreachable commits\n")
        log = ("log", "-p", "--no-walk=unsorted", "--stdin", FORMAT)
        chunks.write(git(repo, *log, stdin="\n".join(extra)))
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
    return {
        "commits": len(seen | set(extra)),
        "pull request heads": pulls,
        "local-only, reflog or unreachable": len(extra),
        "stashes": len(stashes),
        "unreachable blobs": len(blobs),
        "bytes": chunks.total,
        "cut": chunks.cut,
    }


# --- 4 and 7. GitHub --------------------------------------------------------------------


def gh_items(endpoint: str) -> tuple[list[dict] | None, str]:
    found = run("gh", "api", "--paginate", "--slurp", endpoint, timeout=300)
    if found.returncode != 0:
        return None, (found.stderr.strip() or found.stdout.strip() or "failed").splitlines()[0][
            :200
        ]
    pages = json.loads(found.stdout or "[]")
    return [i for page in pages for i in (page if isinstance(page, list) else [page])], ""


def github_texts(slug: str, out: Path, not_run: list[str]) -> dict:
    chunks = Chunks(out, "github")
    counts = {}
    for name, endpoint in GITHUB_TEXTS.items():
        items, error = gh_items(endpoint.format(r=slug))
        if items is None:
            not_run.append(f"GitHub {name}: {error}")
            continue
        for item in items:
            author = (item.get("user") or item.get("owner") or {}).get("login", "")
            chunks.write(f"## {name} · {author}\n")
            for field in TEXT_FIELDS:
                if item.get(field):
                    chunks.write(f"{field}: {item[field]}\n")
            chunks.write("\n")
        counts[name] = len(items)
    chunks.close()
    return counts


def protections(slug: str, tree: Path, not_run: list[str]) -> list[str]:
    lines = []
    found, error = gh_items(f"repos/{slug}")
    features = (found or [{}])[0].get("security_and_analysis") or {}
    for feature in ("secret_scanning", "secret_scanning_push_protection"):
        lines.append(f"- {feature}: {(features.get(feature) or {}).get('status', 'unknown')}")
    workflows = tree / ".github" / "workflows"
    text = "".join(
        p.read_text(errors="replace").lower() for p in workflows.glob("*.y*ml") if p.is_file()
    )
    for scan, tool in CI_SCANS.items():
        lines.append(f"- CI {scan} ({tool}): {'yes' if tool in text else 'no'}")
    dependabot = any((tree / ".github" / f"dependabot.{e}").is_file() for e in ("yml", "yaml"))
    lines.append(f"- Dependabot config: {'yes' if dependabot else 'no'}")
    for name, (endpoint, fields) in ALERTS.items():
        items, error = gh_items(endpoint.format(r=slug))
        if items is None:
            lines.append(f"- open {name} alerts: unknown")
            not_run.append(f"{name} alerts: {error}")
            continue
        lines.append(f"- open {name} alerts: {len(items)}")
        lines += [f"  - {' · '.join(str(v) for v in fields(item))}" for item in items]
    return lines


# --- 5. Secrets -------------------------------------------------------------------------


def text_files(tree: Path):
    for current, dirs, names in os.walk(tree):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in names:
            path = Path(current) / name
            if path.is_symlink() or path.stat().st_size > MAX_FILE_BYTES:
                continue
            data = path.read_bytes()
            if b"\0" not in data[:8192]:
                yield path, data.decode("utf-8", errors="surrogateescape")


def redact(tree: Path) -> list[dict]:
    """Replaces every key shape by REDACTED in the files of TREE; returns them masked."""
    found = []
    for path, text in text_files(tree):
        secrets = set()
        for rule, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                secret = match["secret"]
                if secret == PLACEHOLDER or (rule == "assignment" and CODE.fullmatch(secret)):
                    continue
                secrets.add(secret)
                line = text.count("\n", 0, match.start("secret")) + 1
                found.append({"rule": rule, "path": path, "line": line, "mask": mask(secret)})
        if secrets:
            for secret in sorted(secrets, key=len, reverse=True):
                text = text.replace(secret, PLACEHOLDER)
            path.write_text(text, encoding="utf-8", errors="surrogateescape")
    return found


# --- 6. Watchlist and authors -----------------------------------------------------------


def username_forms(term: str) -> list[str]:
    words = re.findall(r"[^\W\d_]+", term)
    if len(words) < 2 or "@" in term:
        return []
    first, last = words[0].lower(), words[-1].lower()
    return [f"{first}.{last}", f"{first}{last}", f"{first}_{last}", f"{first[0]}{last}"]


def watchlist(path: Path, repo: Path) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"user": [], "agents": []}
    current = None
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if heading := re.match(r"^##\s+(\w+)", line):
                current = heading[1].lower() if heading[1].lower() in sections else None
            elif current and line.strip() and not line.lstrip().startswith(("<", "#")):
                sections[current].append(line.strip())
    identity = [git(repo, "config", key).strip() for key in ("user.name", "user.email")]
    login = run("gh", "api", "user", "--jq", ".login", timeout=60).stdout.strip()
    sections["user"] += [term for term in (*identity, login) if term]
    for name, terms in sections.items():
        forms = [form for term in terms for form in username_forms(term)]
        sections[name] = sorted(set(terms + forms), key=str.lower)
    return sections


class Commits:
    """Finds the commit of a line in a history chunk: the nearest `commit` line above it."""

    def __init__(self) -> None:
        self.index: dict[Path, tuple[list[int], list[str]]] = {}

    def of(self, path: Path, line: int) -> str:
        if path not in self.index:
            numbers, shas = [], []
            with path.open(encoding="utf-8", errors="replace") as lines:
                for number, text in enumerate(lines, 1):
                    if found := COMMIT.match(text):
                        numbers.append(number)
                        shas.append(found[1][:10])
            self.index[path] = (numbers, shas)
        numbers, shas = self.index[path]
        at = bisect.bisect_right(numbers, line) - 1
        return shas[at] if at >= 0 else ""


def search(terms: list[str], terms_file: Path, tree: Path, commits: Commits) -> list[str]:
    terms_file.write_text("\n".join(terms) + "\n", encoding="utf-8")
    if not terms:
        return []
    command = ("rg", "-n", "-i", "-w", "-F", "--hidden", "--no-heading", "--color=never")
    found = run(*command, "-g", "!.git", "-f", str(terms_file), str(tree)).stdout.splitlines()
    hits = []
    for hit in found:
        path, line, text = hit.split(":", 2)
        if COMMIT.match(text):  # an author line: the authors section lists it
            continue
        where = Path(path).relative_to(tree).as_posix()
        sha = commits.of(Path(path), int(line)) if where.startswith(".audit/history/") else ""
        term = next((t for t in terms if t.lower() in text.lower()), "?")
        commit = f" (commit {sha})" if sha else ""
        hits.append(f"- `{term}` · {where}:{line}{commit} · {text.strip()[:160]}")
    return hits


def authors(tree: Path, terms: dict[str, list[str]]) -> list[str]:
    counts: Counter[str] = Counter()
    for path in sorted((tree / ".audit" / "history").glob("*.patch")):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if found := COMMIT.match(line):
                counts.update({found[2], found[3]})
    lines = []
    for identity, count in counts.most_common():
        low = identity.lower()
        kind = next((k for k, ts in terms.items() if any(t.lower() in low for t in ts)), None)
        kind = kind or ("noreply" if "noreply" in low else "unlisted: judge it")
        lines.append(f"- {identity} · {count} · {kind}")
    return lines


# --- 8. Context -------------------------------------------------------------------------


def security_principles() -> str:
    text = PRINCIPLES.read_text(encoding="utf-8") if PRINCIPLES.is_file() else ""
    found = re.search(r"^## Security\n.*?(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return found[0].strip() if found else "(the presets' Security section was not found)"


def listing(lines: list[str]) -> list[str]:
    extra = [f"- … {len(lines) - MAX_LISTED} more"] if len(lines) > MAX_LISTED else []
    return (lines[:MAX_LISTED] + extra) or ["- none"]


# --- Commands ---------------------------------------------------------------------------


def prepare(args: argparse.Namespace) -> int:
    repo = Path(run("git", "-C", args.repo, "rev-parse", "--show-toplevel").stdout.strip())
    if not repo.parts:
        raise SystemExit(f"{args.repo}: not a Git repository")
    work = Path(args.work).resolve()
    if work.exists() and any(work.iterdir()):
        raise SystemExit(f"{work}: not empty")
    work.mkdir(parents=True, exist_ok=True)
    tree, audit = work / "tree", work / "tree" / ".audit"
    added = run("git", "-C", str(repo), "worktree", "add", "-q", "--detach", str(tree), "HEAD")
    if added.returncode != 0:
        raise SystemExit(f"worktree: {added.stderr.strip()}")
    not_run: list[str] = []

    files = run("git", "-C", str(tree), "ls-files", "-z").stdout.split("\0")
    files = [f for f in files if f]
    secret_named = [f for f in files if matches(f, SECRET_NAMES)]
    manifests = [f for f in files if matches(f, MANIFESTS)]
    hot = [f for f in files if matches(f, HOT_SPOTS)]

    clones, slug = mirrors(repo, work, not_run)
    stats = history(repo, clones, audit / "history")
    texts: dict[str, int] = {}
    guards: list[str] = ["- not run: --no-github" if args.no_github else "- not on GitHub"]
    if args.no_github:
        not_run.append("GitHub texts, protections and alerts: --no-github")
    elif slug:
        texts = github_texts(slug, audit / "github", not_run)
        guards = protections(slug, tree, not_run)
    if stats["cut"]:
        not_run.append(f"history past {MAX_BYTES // 1_000_000} MB: not collected")

    secrets = redact(tree)
    commits = Commits()
    for secret in secrets:
        where = secret["path"].relative_to(tree).as_posix()
        sha = (
            commits.of(secret["path"], secret["line"])
            if where.startswith(".audit/history/")
            else ""
        )
        secret["where"] = f"{where}:{secret['line']}" + (f" (commit {sha})" if sha else "")

    default = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    watch_path = Path(args.watchlist) if args.watchlist else default / "dtb" / "security-audit.md"
    if not watch_path.is_file():
        not_run.append(f"watchlist: {watch_path} not found; only the git identity was searched")
    terms = watchlist(watch_path, repo)
    hits = {name: search(ts, work / f"{name}.terms", tree, commits) for name, ts in terms.items()}

    audit_files = sorted(p for p in audit.rglob("*") if p.is_file())
    held = [f"- {p.relative_to(tree).as_posix()}: {p.stat().st_size} bytes" for p in audit_files]
    scope = (
        f"{len(files)} files · {stats['commits']} commits ({stats['pull request heads']} pull"
        f" request heads, {stats['local-only, reflog or unreachable']} local-only, reflog or"
        f" unreachable) · {stats['stashes']} stashes · {stats['unreachable blobs']} orphaned"
        f" blobs · GitHub: " + (", ".join(f"{n} {k}" for k, n in texts.items()) or "none")
    )
    (work / "context.md").write_text(
        "\n".join(
            [
                "# Context",
                "",
                CONTEXT_TODO,
                "",
                "## Inventory",
                "",
                scope,
                "",
                "Manifests and lockfiles:",
                *listing([f"- {f}" for f in manifests]),
                "",
                "Hot spots (config, CI, fixtures, notebooks, agent files):",
                *listing([f"- {f}" for f in hot]),
                "",
                "## What .audit/ holds",
                "",
                *listing(held),
                "",
                security_principles(),
                "",
            ]
        ),
        encoding="utf-8",
    )
    (work / "local.md").write_text(
        "\n".join(
            [
                f"# Local pass: {repo.name} @ {git(repo, 'rev-parse', '--short', 'HEAD').strip()}",
                "",
                f"Scope: {scope}",
                f"Tree: {tree} · context: {work / 'context.md'}",
                "",
                "## Not run",
                *listing([f"- {line}" for line in not_run]),
                "",
                "## Tracked files named like secrets (hidden from the auditors)",
                *listing([f"- {f}" for f in secret_named]),
                "",
                "## Secrets redacted (masked)",
                *listing([f"- {s['rule']} · {s['where']} · `{s['mask']}`" for s in secrets]),
                "",
                "## Watchlist hits: user (P0)",
                *listing(hits["user"]),
                "",
                "## Watchlist hits: agents (P1)",
                *listing(hits["agents"]),
                "",
                "## Commit authors and committers",
                *listing(authors(tree, terms)),
                "",
                "## Protections and open alerts",
                *guards,
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(f"{work / 'local.md'}\n{scope}\n{len(secrets)} secrets redacted · "
          f"{len(hits['user'])} user hits · {len(hits['agents'])} agent hits · "
          f"{len(not_run)} not run")  # fmt: skip
    return 0


def clean(args: argparse.Namespace) -> int:
    repo, work = Path(args.repo), Path(args.work)
    run("git", "-C", str(repo), "worktree", "remove", "--force", str(work / "tree"))
    run("git", "-C", str(repo), "worktree", "prune")
    shutil.rmtree(work, ignore_errors=True)
    print(git(repo, "status", "--short") or "checkout unchanged")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare")
    prepare_parser.add_argument("--repo", required=True, help="The audited repository.")
    prepare_parser.add_argument("--work", required=True, help="An empty scratch folder.")
    prepare_parser.add_argument("--no-github", action="store_true")
    prepare_parser.add_argument("--watchlist", help="Default: the dtb security-audit watchlist.")
    clean_parser = commands.add_parser("clean")
    clean_parser.add_argument("--repo", required=True)
    clean_parser.add_argument("--work", required=True)
    args = parser.parse_args()
    return prepare(args) if args.command == "prepare" else clean(args)


if __name__ == "__main__":
    sys.exit(main())
