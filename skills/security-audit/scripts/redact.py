"""Mask the secrets of a gitleaks report, and take them out of a disposable worktree.

Usage:
    redact.py --report RAW.json --out MASKED.json [--tree TREE]

RAW.json is a gitleaks report written without --redact, so it holds the secrets. This script
writes MASKED.json, where each secret reads as its first 4 characters, an ellipsis and its
length (`ghp_…(40)`), and then deletes RAW.json, so no file of the audit keeps a secret.

With --tree, every secret found in a file of TREE is replaced there by REDACTED before the
external auditors read TREE. TREE must be a disposable worktree: its files are rewritten.
It prints one line per secret: rule, file, line, mask.
"""

import argparse
import json
import sys
from pathlib import Path

PLACEHOLDER = "REDACTED"
SHOWN = 4


def mask(secret: str) -> str:
    return f"{secret[:SHOWN]}…({len(secret)})"


def inside(tree: Path, name: str) -> Path | None:
    path = Path(name)
    path = (path if path.is_absolute() else tree / path).resolve()
    return path if tree in path.parents and path.is_file() else None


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
    files = redact(Path(args.tree).resolve(), findings) if args.tree else 0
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
