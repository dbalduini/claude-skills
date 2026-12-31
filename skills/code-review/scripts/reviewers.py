"""Run independent PR reviewers on other models, in parallel, read-only.

Usage:
    reviewers.py run --root TREE [--diff DIFF] --context CONTEXT --out DIR [--model SPEC ...]
                     [--prompt PROMPT] [--turns N] [--seconds N]
    reviewers.py models [--model SPEC ...]

A model SPEC is `openrouter:<id>` or `opencode:<provider>/<id>`.

`openrouter:` reviewers are agents run by this script: the model talks to the OpenRouter
chat API and can call three tools, `read_file`, `grep` and `list_files`, which this script
implements over TREE only. They cannot write, run commands, reach the network or read
outside TREE, because no such tool exists. The key comes from OPENROUTER_API_KEY or, when
unset, from the OpenRouter credential stored by OpenCode (`opencode auth export`).

`opencode:` reviewers go through `opencode run --agent reviewer`, for models that only
OpenCode can reach, such as the Astra through the ChatGPT login. The `reviewer` agent
allows only read, grep and glob. It lives in this skill's `opencode/`, which the script
hands to OpenCode as OPENCODE_CONFIG_DIR, so TREE may be any repository.

Every reviewer gets the same instructions (`../references/reviewer-prompt.md`, or --prompt), the
context and the diff (when given), works without seeing the others, and ends with a JSON block.
Other skills reuse it with their own prompt: `security-audit` runs its auditors without a diff. `run` writes
`DIR/<name>.json` per reviewer and prints one summary line each. `models` checks that the
ids exist.
"""

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MODELS = [
    "openrouter:deepseek/deepseek-v4.1-flash-1017",
    "openrouter:z-ai/glm-5.3-flash",
    "opencode:openai/gpt-6.3-astra",
]
API = "https://openrouter.ai/api/v1"
SKILL = Path(__file__).resolve().parents[1]
PROMPT = SKILL / "references" / "reviewer-prompt.md"
# The `reviewer` agent, found by OpenCode wherever TREE is.
OPENCODE_DIR = SKILL / "opencode"
MAX_TURNS = 12
BUDGET_SECONDS = 300
MAX_TOOL_OUTPUT = 40_000
MAX_FILE_BYTES = 2_000_000
TOOL_SECONDS = 30
MAX_HITS = 200
RG_ERROR = 2
# What `opencode run` needs from the environment; every other variable (API keys) stays out.
OPENCODE_ENV = (
    "PATH",
    "HOME",
    "USER",
    "LANG",
    "TMPDIR",
    "TERM",
    "XDG_CONFIG_HOME",
    "XDG_DATA_HOME",
)
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".ruff_cache", ".pytest_cache"}
SECRET_NAMES = (
    "*.env",
    "*.env.*",
    ".env",
    "*.pem",
    "*.key",
    "id_rsa*",
    "*.p12",
    "*.pfx",
    "*.jks",
    "*.keystore",
    "credentials*.json",
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a repository file, with line numbers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path relative to the root."},
                    "offset": {"type": "integer", "description": "First line, from 1."},
                    "limit": {"type": "integer", "description": "How many lines, up to 800."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "grep",
            "description": "Search the repository's text files for a regex (ripgrep syntax).",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string"},
                    "glob": {
                        "type": "string",
                        "description": "Path filter, e.g. tests/**/*.py.",
                    },
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List the repository files that match a glob.",
            "parameters": {
                "type": "object",
                "properties": {"glob": {"type": "string", "description": "E.g. src/**/*.py"}},
                "required": ["glob"],
            },
        },
    },
]


@dataclass(frozen=True)
class Spec:
    backend: str
    model: str

    @property
    def name(self) -> str:
        return re.sub(r"[^a-z0-9.-]+", "-", self.model.split("/")[-1].lower()).strip("-")


def parse_spec(text: str) -> Spec:
    backend, sep, model = text.partition(":")
    if not sep or backend not in {"openrouter", "opencode"} or not model:
        raise SystemExit(
            f"Invalid model: {text!r}. Use openrouter:<id> or opencode:<provider>/<id>."
        )
    return Spec(backend, model)


# --- Read-only tools over the worktree -------------------------------------------------


class Sandbox:
    """Resolves paths inside one directory and refuses anything outside it or secret-looking."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def resolve(self, relative: str) -> Path:
        path = (self.root / relative.lstrip("/")).resolve()
        if path != self.root and self.root not in path.parents:
            raise PermissionError(f"{relative}: outside the repository")
        parts = path.relative_to(self.root).parts
        if any(part in SKIP_DIRS for part in parts) or self.secret(path):
            raise PermissionError(f"{relative}: path not allowed")
        return path

    @staticmethod
    def secret(path: Path) -> bool:
        return any(fnmatch.fnmatch(path.name, pattern) for pattern in SECRET_NAMES)

    def files(self, pattern: str = "**/*") -> list[Path]:
        found = []
        for current, dirs, names in os.walk(self.root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(names):
                path = Path(current) / name
                relative = path.relative_to(self.root).as_posix()
                if self.secret(path) or not fnmatch.fnmatch(relative, pattern):
                    continue
                try:
                    self.resolve(relative)  # a symlink pointing outside is skipped
                except PermissionError:
                    continue
                found.append(path)
        return found

    def read_file(self, path: str, offset: int = 1, limit: int = 400) -> str:
        target = self.resolve(path)
        if not target.is_file():
            return f"{path}: not a file"
        if target.stat().st_size > MAX_FILE_BYTES:
            return f"{path}: file larger than {MAX_FILE_BYTES // 1_000_000} MB; use grep"
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        start = max(offset, 1)
        end = min(start - 1 + min(max(limit, 1), 800), len(lines))
        body = "\n".join(f"{n:>5}\t{lines[n - 1]}" for n in range(start, end + 1))
        more = (
            f"\n[{len(lines) - end} more lines; continue with offset={end + 1}]"
            if end < len(lines)
            else ""
        )
        return f"{path} ({len(lines)} lines)\n{body}{more}"

    def grep(self, pattern: str, glob: str = "**/*") -> str:
        """Search with ripgrep: its regex engine has no backtracking, and the call has a timeout."""
        # `!.git/` matches only a directory; in a worktree `.git` is a file holding a home path.
        excluded = [
            f"!{name}" for name in (*SECRET_NAMES, *SKIP_DIRS, *(f"{d}/" for d in SKIP_DIRS))
        ]
        command = [
            "rg",
            "--line-number",
            "--no-heading",
            "--color=never",
            "--hidden",
            "--no-ignore",
        ]
        command += [f"--max-filesize={MAX_FILE_BYTES}", "--max-columns=300", "--glob", glob]
        for exclusion in excluded:
            command += ["--glob", exclusion]
        try:
            found = subprocess.run(
                [*command, "--regexp", pattern, "."],
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=TOOL_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return f"grep took over {TOOL_SECONDS}s; narrow the pattern or the glob"
        if found.returncode == RG_ERROR:
            return f"error: {found.stderr.strip()[:300]}"
        hits = [line.removeprefix("./") for line in found.stdout.splitlines()]
        if len(hits) > MAX_HITS:
            return (
                "\n".join(hits[:MAX_HITS])
                + f"\n[stopped at {MAX_HITS} results; narrow the pattern]"
            )
        return "\n".join(hits) or "no results"

    def list_files(self, glob: str) -> str:
        paths = [p.relative_to(self.root).as_posix() for p in self.files(glob)]
        extra = f"\n[{len(paths) - 500} more]" if len(paths) > 500 else ""
        return "\n".join(paths[:500]) + extra or "no files"

    def call(self, name: str, arguments: str) -> str:
        try:
            args = json.loads(arguments or "{}")
            handler = {
                "read_file": self.read_file,
                "grep": self.grep,
                "list_files": self.list_files,
            }[name]
            output = handler(**args)
        except KeyError:
            output = f"unknown tool: {name}"
        except (PermissionError, TypeError, ValueError, re.error, OSError) as error:
            output = f"error: {error}"
        if len(output) > MAX_TOOL_OUTPUT:
            output = output[:MAX_TOOL_OUTPUT] + "\n[output cut; ask for a smaller span]"
        return output


# --- Backends ---------------------------------------------------------------------------


def openrouter_key() -> str:
    if key := os.environ.get("OPENROUTER_API_KEY"):
        return key
    exported = subprocess.run(
        ["opencode", "auth", "export"], capture_output=True, text=True, check=False
    )
    if exported.returncode == 0:
        for credential in json.loads(exported.stdout):
            value = credential.get("value", {})
            if (
                credential.get("integrationID") == "openrouter"
                and credential.get("active")
                and value.get("key")
            ):
                return value["key"]
    raise SystemExit("No OpenRouter key: set OPENROUTER_API_KEY or run `opencode auth login`.")


def post(path: str, payload: dict, key: str) -> dict:
    request = urllib.request.Request(
        API + path,
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "X-Title": "dtb-code-review",
        },
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=600) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code not in {408, 429, 500, 502, 503, 504} or attempt == 3:
                raise RuntimeError(
                    f"OpenRouter {error.code}: {error.read().decode(errors='replace')[:500]}"
                ) from error
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt == 3:
                raise RuntimeError(f"OpenRouter unreachable: {error}") from error
        time.sleep(5 * 2**attempt)
    raise AssertionError("unreachable")


def run_openrouter(
    spec: Spec, instructions: str, message: str, sandbox: Sandbox, key: str, limits: tuple[int, int]
) -> dict:
    max_turns, budget_seconds = limits
    messages = [{"role": "system", "content": instructions}, {"role": "user", "content": message}]
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "cost": 0.0}
    tool_calls = 0
    started = time.monotonic()
    for turn in range(1, max_turns + 2):
        last = turn > max_turns or time.monotonic() - started > budget_seconds
        if last:
            messages.append(
                {
                    "role": "user",
                    "content": "No more tools. Deliver now, with the JSON block.",
                }
            )
        payload = {"model": spec.model, "messages": messages, "usage": {"include": True}}
        if not last:
            payload["tools"] = TOOLS
        response = post("/chat/completions", payload, key)
        for field in usage:
            usage[field] += (response.get("usage") or {}).get(field) or 0
        choice = response["choices"][0]["message"]
        messages.append(
            {k: v for k, v in choice.items() if k in {"role", "content", "tool_calls"} and v}
        )
        calls = choice.get("tool_calls") or []
        names = ", ".join(c["function"]["name"] for c in calls) or "end"
        print(f"[{spec.name}] turn {turn}: {names}", file=sys.stderr, flush=True)
        if not calls:
            return {
                "text": choice.get("content") or "",
                "turns": turn,
                "tool_calls": tool_calls,
                "usage": usage,
            }
        for call in calls:
            tool_calls += 1
            function = call["function"]
            output = sandbox.call(function["name"], function.get("arguments", ""))
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": output})
    raise RuntimeError("the model did not finish the review")


def opencode_env() -> dict[str, str]:
    """The environment of `opencode run`, with the `reviewer` agent of this skill."""
    kept = {name: os.environ[name] for name in OPENCODE_ENV if name in os.environ}
    return kept | {"OPENCODE_CONFIG_DIR": str(OPENCODE_DIR)}


def run_opencode(
    spec: Spec, instructions: str, message: str, root: Path, diff: Path | None
) -> dict:
    attached = ["-f", str(diff)] if diff else []
    process = subprocess.run(
        [
            "opencode",
            "--standalone",
            "run",
            "--archived",
            "--agent",
            "reviewer",
            "--model",
            spec.model,
            *attached,
            instructions + "\n\n---\n\n" + message,
        ],
        cwd=root,
        env=opencode_env(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=1800,
        check=False,
    )
    log = ANSI.sub("", process.stderr + process.stdout)
    # OpenCode falls back to another agent when the name does not match: not read-only.
    agents = set(re.findall(r"^> (\S+) · ", log, re.MULTILINE))
    if agents != {"reviewer"}:
        raise RuntimeError(
            f"OpenCode did not run only the reviewer agent (saw {sorted(agents)}): {log[-500:]}"
        )
    if process.returncode != 0:
        raise RuntimeError(f"opencode exited with {process.returncode}: {log[-500:]}")
    return {"text": ANSI.sub("", process.stdout)}


# --- Orchestration ----------------------------------------------------------------------

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
JSON_BLOCK = re.compile(r"```json\s*(\{.*?\})\s*```", re.DOTALL)


def parse_review(text: str) -> dict | None:
    for block in reversed(JSON_BLOCK.findall(text)):
        try:
            review = json.loads(block)
        except json.JSONDecodeError:
            continue
        if isinstance(review, dict) and isinstance(review.get("findings"), list):
            return review
    return None


def review_one(spec: Spec, args: argparse.Namespace, key: str | None) -> dict:
    instructions = Path(args.prompt).read_text(encoding="utf-8")
    context = Path(args.context).read_text(encoding="utf-8")
    diff = Path(args.diff) if args.diff else None
    started = time.monotonic()
    result = {"model": spec.model, "backend": spec.backend, "name": spec.name}
    try:
        if spec.backend == "openrouter":
            message = context
            if diff:
                text = diff.read_text(encoding="utf-8", errors="replace")
                message += f"\n\n## The diff\n\n```diff\n{text}\n```"
            assert key is not None
            sandbox = Sandbox(Path(args.root))
            limits = (args.turns, args.seconds)
            result |= run_openrouter(spec, instructions, message, sandbox, key, limits)
        else:
            message = context + ("\n\nThe diff is in the attached file." if diff else "")
            result |= run_opencode(spec, instructions, message, Path(args.root), diff)
        review = parse_review(result["text"])
        result["status"] = "ok" if review else "no-json"
        result["review"] = review
    except Exception as error:  # noqa: BLE001 - one failing reviewer must not stop the others
        result |= {"status": "error", "error": str(error)}
    result["seconds"] = round(time.monotonic() - started, 1)
    Path(args.out, f"{spec.name}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result


def run(args: argparse.Namespace) -> int:
    specs = [parse_spec(m) for m in args.model or DEFAULT_MODELS]
    Path(args.out).mkdir(parents=True, exist_ok=True)
    key = openrouter_key() if any(s.backend == "openrouter" for s in specs) else None
    with ThreadPoolExecutor(max_workers=len(specs)) as pool:
        results = list(pool.map(lambda spec: review_one(spec, args, key), specs))
    for result in results:
        review = result.get("review") or {}
        cost = (result.get("usage") or {}).get("cost")
        print(
            f"{result['name']}\t{result['status']}\t{len(review.get('findings', []))} findings"
            f"\t{result['seconds']}s"
            + (f"\tUS$ {cost:.4f}" if cost else "")
            + (f"\t{result['error']}" if result.get("error") else "")
        )
    return 0 if any(r["status"] == "ok" for r in results) else 1


def models(args: argparse.Namespace) -> int:
    specs = [parse_spec(m) for m in args.model or DEFAULT_MODELS]
    with urllib.request.urlopen(API + "/models", timeout=60) as response:
        available = {m["id"]: m for m in json.load(response)["data"]}
    listed = subprocess.run(
        ["opencode", "models"], capture_output=True, text=True, check=False
    ).stdout.split()
    missing = 0
    for spec in specs:
        if spec.backend == "openrouter":
            info = available.get(spec.model)
            tools = info and "tools" in (info.get("supported_parameters") or [])
            state = "ok" if tools else ("no tools" if info else "missing")
        else:
            state = "ok" if spec.model in listed else "missing"
        missing += state != "ok"
        print(f"{spec.backend}:{spec.model}\t{state}")
    return 1 if missing else 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run")
    run_parser.add_argument("--root", required=True, help="Worktree of the change's branch.")
    run_parser.add_argument("--diff", help="The change; left out for a whole-repository pass.")
    run_parser.add_argument("--context", required=True, help="Markdown with what to look at.")
    run_parser.add_argument("--prompt", default=str(PROMPT), help="The reviewers' instructions.")
    run_parser.add_argument("--turns", type=int, default=MAX_TURNS, help="Tool rounds per model.")
    run_parser.add_argument("--seconds", type=int, default=BUDGET_SECONDS, help="Time per model.")
    run_parser.add_argument("--out", required=True)
    run_parser.add_argument("--model", action="append")
    models_parser = commands.add_parser("models")
    models_parser.add_argument("--model", action="append")
    args = parser.parse_args()
    return run(args) if args.command == "run" else models(args)


if __name__ == "__main__":
    sys.exit(main())
