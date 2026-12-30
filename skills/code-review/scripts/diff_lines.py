"""Map unified-diff lines to file line numbers and check review comment anchors.

Usage:
    diff_lines.py annotate DIFF
    diff_lines.py check DIFF PAYLOAD [--fix]

`annotate` prints every line inside a hunk as `path  LEFT_LINE  RIGHT_LINE  text`, so the
line numbers of a review comment come from the file, not from the position in the diff.
A removed line has only LEFT, an added line only RIGHT, and a context line both.

`check` reads the JSON payload for `POST /repos/{owner}/{repo}/pulls/{n}/reviews` and
verifies that every comment points at a path, side and line range that exists in one hunk
of the diff, and prints the code at each valid anchor so it can be compared with what the
comment talks about. It exits 1 if any comment is invalid. With `--fix`, it moves invalid comments
into the review body instead and rewrites PAYLOAD, so the review can still be published.
"""

import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


@dataclass(frozen=True)
class DiffLine:
    path: str
    hunk: int
    left: int | None
    right: int | None
    text: str


def _path(header: str) -> str | None:
    name = header[4:].split("\t")[0].strip()
    if name.startswith('"') and name.endswith('"'):
        # Git quotes paths with non-ASCII bytes as C strings with octal escapes.
        name = name[1:-1].encode("latin-1").decode("unicode_escape").encode("latin-1").decode()
    if name == "/dev/null":
        return None
    return name[2:] if name.startswith(("a/", "b/")) else name


def parse(diff: str) -> list[DiffLine]:
    """Return every line inside a hunk with its line number on each side."""
    lines: list[DiffLine] = []
    old_path: str | None = None
    path: str | None = None
    hunk = 0
    left = right = 0
    in_hunk = False
    for raw in diff.splitlines():
        if raw.startswith("diff --git "):
            in_hunk = False
        elif raw.startswith("--- ") and not in_hunk:
            old_path = _path(raw)
        elif raw.startswith("+++ ") and not in_hunk:
            path = _path(raw) or old_path
        elif match := HUNK.match(raw):
            in_hunk = True
            hunk += 1
            left, right = int(match[1]), int(match[2])
        elif in_hunk and path and raw[:1] in {" ", "-", "+", ""}:
            kind, text = raw[:1], raw[1:]
            if kind == "-":
                lines.append(DiffLine(path, hunk, left, None, text))
                left += 1
            elif kind == "+":
                lines.append(DiffLine(path, hunk, None, right, text))
                right += 1
            else:
                lines.append(DiffLine(path, hunk, left, right, text))
                left += 1
                right += 1
    return lines


def annotate(lines: list[DiffLine]) -> str:
    def number(value: int | None) -> str:
        return "-" if value is None else str(value)

    return "\n".join(
        f"{line.path}\t{number(line.left)}\t{number(line.right)}\t{line.text}" for line in lines
    )


def anchors(lines: list[DiffLine]) -> dict[tuple[str, str, int], DiffLine]:
    """Map (path, side, line) to the diff line at that position."""
    found: dict[tuple[str, str, int], DiffLine] = {}
    for line in lines:
        if line.left is not None:
            found[(line.path, "LEFT", line.left)] = line
        if line.right is not None:
            found[(line.path, "RIGHT", line.right)] = line
    return found


def problem(comment: dict, found: dict[tuple[str, str, int], DiffLine]) -> str | None:
    """Explain why a comment cannot be anchored, or return None if it can."""
    path, line = comment.get("path"), comment.get("line")
    side = comment.get("side", "RIGHT")
    if not isinstance(path, str) or not isinstance(line, int):
        return "falta path ou line"
    end = found.get((path, side, line))
    if end is None:
        return f"{path} {side} {line} não está em nenhum hunk do diff"
    start_line = comment.get("start_line")
    if start_line is None:
        return None
    start_side = comment.get("start_side", side)
    start = found.get((path, start_side, start_line))
    if start is None:
        return f"{path} {start_side} {start_line} não está em nenhum hunk do diff"
    if start.hunk != end.hunk:
        return f"{path} {start_line}-{line} atravessa hunks diferentes"
    if start_side == side and start_line >= line:
        return f"{path} start_line {start_line} deve ser menor que line {line}"
    return None


def check(diff: str, payload_path: Path, fix: bool) -> int:
    payload = json.loads(payload_path.read_text())
    found = anchors(parse(diff))
    valid, moved = [], defaultdict(list)
    for comment in payload.get("comments", []):
        reason = problem(comment, found)
        if reason is None:
            valid.append(comment)
            side = comment.get("side", "RIGHT")
            text = found[(comment["path"], side, comment["line"])].text
            print(f"{comment['path']}:{side}:{comment['line']}\t{text.strip()}")
            continue
        print(f"inválido: {reason}", file=sys.stderr)
        where = f"{comment.get('path')}:{comment.get('line')}"
        moved[where].append(comment.get("body", ""))
    if not moved:
        print(f"ok: {len(valid)} comentário(s) ancorados no diff")
        return 0
    if not fix:
        return 1
    notes = "\n\n".join(
        f"**`{where}`**\n\n{body}" for where, bodies in moved.items() for body in bodies
    )
    payload["comments"] = valid
    payload["body"] = (
        f"{payload.get('body', '').rstrip()}\n\n### Comentários fora do diff\n\n{notes}\n"
    )
    payload_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(f"corrigido: {sum(map(len, moved.values()))} comentário(s) movidos para o body")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "annotate":
        print(annotate(parse(Path(argv[1]).read_text())))
        return 0
    if len(argv) in {3, 4} and argv[0] == "check" and argv[3:] in ([], ["--fix"]):
        return check(Path(argv[1]).read_text(), Path(argv[2]), fix=len(argv) == 4)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
