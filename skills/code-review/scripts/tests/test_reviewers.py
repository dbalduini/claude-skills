"""The code-review reviewers read only inside the PR worktree and never secret files."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "reviewers.py"
spec = importlib.util.spec_from_file_location("reviewers", SCRIPT)
assert spec and spec.loader
reviewers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reviewers)


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    root = tmp_path / "tree"
    (root / "src").mkdir(parents=True)
    (root / "src/a.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
    (root / ".env").write_text("TOKEN=s\n", encoding="utf-8")
    (root / ".git").mkdir()
    (root / ".git/config").write_text("[core]\n", encoding="utf-8")
    (tmp_path / "outside.txt").write_text("fora\n", encoding="utf-8")
    (root / "link.txt").symlink_to(tmp_path / "outside.txt")
    return root


def test_reads_inside_with_line_numbers(tree: Path) -> None:
    out = reviewers.Sandbox(tree).read_file("src/a.py", offset=2)
    assert "    2\ty = 2" in out and "x = 1" not in out


@pytest.mark.parametrize(
    "path", ["../outside.txt", "/../outside.txt", "link.txt", ".env", ".git/config"]
)
def test_refuses_outside_secret_and_git(tree: Path, path: str) -> None:
    out = reviewers.Sandbox(tree).call("read_file", f'{{"path": "{path}"}}')
    assert out.startswith("erro:")


def test_grep_and_list_skip_refused_files(tree: Path) -> None:
    sandbox = reviewers.Sandbox(tree)
    assert sandbox.list_files("**") == "src/a.py"
    assert "fora" not in sandbox.grep("fora|TOKEN|core")


def test_parse_review_takes_last_valid_json_block() -> None:
    text = '```json\n{"x": 1}\n```\ntexto\n```json\n{"verdict": "ok", "findings": []}\n```'
    assert reviewers.parse_review(text) == {"verdict": "ok", "findings": []}


def test_spec_names_and_backends() -> None:
    assert reviewers.parse_spec("opencode:openai/gpt-6.3-astra").name == "gpt-6.3-astra"
    with pytest.raises(SystemExit):
        reviewers.parse_spec("deepseek/x")


def test_opencode_finds_the_reviewer_agent_of_the_skill() -> None:
    config = Path(reviewers.opencode_env()["OPENCODE_CONFIG_DIR"])
    assert config == SCRIPT.parents[1] / "opencode"
    assert (config / "agents/reviewer.md").is_file()


def test_grep_finds_with_line_numbers_and_survives_a_backtracking_pattern(tree: Path) -> None:
    sandbox = reviewers.Sandbox(tree)
    assert sandbox.grep("y = 2") == "src/a.py:2:y = 2"
    (tree / "src/b.txt").write_text("a" * 5000 + "!\n", encoding="utf-8")
    assert sandbox.grep("(a+)+$", "src/*.txt") == "nenhum resultado"


def test_read_file_refuses_huge_files(tree: Path) -> None:
    (tree / "big.txt").write_bytes(b"x" * (reviewers.MAX_FILE_BYTES + 1))
    assert "maior que" in reviewers.Sandbox(tree).read_file("big.txt")


def test_opencode_gets_no_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret")
    env = reviewers.opencode_env()
    assert "OPENROUTER_API_KEY" not in env and "PATH" in env
