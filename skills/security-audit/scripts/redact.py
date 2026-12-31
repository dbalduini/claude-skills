"""Mask the secrets of a gitleaks report, and take them out of a disposable worktree.

Usage:
    redact.py --report RAW.json --out MASKED.json [--tree TREE]

RAW.json is a gitleaks report written without --redact, so it holds the secrets. This script
writes MASKED.json, where each secret reads as its first 4 characters, an ellipsis and its
length (`ghp_…(40)`), and then deletes RAW.json, so no file of the audit keeps a secret.

With --tree, every secret is replaced by REDACTED in the files of TREE before the external
auditors read it: those gitleaks found, and every match of the key shapes below, which catch
what gitleaks misses (a password inside a connection URL, an assignment to a secret-named
key). Redacting a placeholder too costs nothing; sending a real secret costs the account.
TREE must be a disposable worktree: its files are rewritten. The shape matches join the
masked report with a `shape:` rule. It prints one line per secret: rule, file:line, commit, mask.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

PLACEHOLDER = "REDACTED"
SHOWN = 4
MAX_FILE_BYTES = 5_000_000
# Each shape's `secret` group is what gets replaced. An assignment whose value is a call or an
# index (`os.environ.get(...)`) is code, not a secret.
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
# A dotted name (`settings.db.password`) assigned to a secret-named key is code.
CODE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+")


def mask(secret: str) -> str:
    return f"{secret[:SHOWN]}…({len(secret)})"


def inside(tree: Path, name: str) -> Path | None:
    path = Path(name)
    path = (path if path.is_absolute() else tree / path).resolve()
    return path if tree in path.parents and path.is_file() else None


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


def shapes(tree: Path) -> list[dict]:
    """Finds the key shapes in every text file of TREE, as gitleaks-like findings."""
    found = []
    for path, text in text_files(tree):
        for rule, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                secret = match.group("secret")
                if secret == PLACEHOLDER or (rule == "assignment" and CODE.fullmatch(secret)):
                    continue
                found.append(
                    {
                        "RuleID": f"shape:{rule}",
                        "File": str(path),
                        "StartLine": text.count("\n", 0, match.start("secret")) + 1,
                        "Secret": secret,
                        "Match": match.group(0),
                    }
                )
    return found


def redact(tree: Path, findings: list[dict]) -> int:
    by_file: dict[Path, set[str]] = {}
    for finding in findings:
        secret = finding.get("Secret") or ""
        path = inside(tree, finding.get("File") or "")
        if secret and path:
            by_file.setdefault(path, set()).add(secret)
    for path, secrets in by_file.items():
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        for secret in sorted(secrets, key=len, reverse=True):
            text = text.replace(secret, PLACEHOLDER)
        path.write_text(text, encoding="utf-8", errors="surrogateescape")
    return len(by_file)


def masked(finding: dict) -> dict:
    secret = finding.get("Secret") or ""
    result = dict(finding)
    result["Secret"] = mask(secret) if secret else ""
    if secret:
        result["Match"] = (finding.get("Match") or "").replace(secret, result["Secret"])
        result["Line"] = (finding.get("Line") or "").replace(secret, result["Secret"])
    return result


def known(findings: list[dict]) -> set[tuple[str, str]]:
    return {(str(f.get("File")), f.get("Secret") or "") for f in findings}


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--report", required=True, help="gitleaks JSON, written without --redact")
    parser.add_argument("--out", required=True, help="Where to write the masked report.")
    parser.add_argument("--tree", help="Disposable worktree to take the secrets out of.")
    args = parser.parse_args()

    raw = Path(args.report)
    findings = json.loads(raw.read_text(encoding="utf-8") or "[]") if raw.exists() else []
    files = 0
    if args.tree:
        tree = Path(args.tree).resolve()
        for finding in findings:  # gitleaks may report paths relative to where it ran
            path = inside(tree, finding.get("File") or "")
            finding["File"] = str(path) if path else finding.get("File")
        seen = known(findings)
        findings += [f for f in shapes(tree) if (f["File"], f["Secret"]) not in seen]
        files = redact(tree, findings)
    report = [masked(f) for f in findings]
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    raw.unlink(missing_ok=True)

    for finding in report:
        print(
            f"{finding.get('RuleID')}\t{finding.get('File')}:{finding.get('StartLine')}"
            f"\t{finding.get('Commit', '')[:10]}\t{finding['Secret']}"
        )
    if args.tree:
        print(f"{files} files redacted in {args.tree}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
