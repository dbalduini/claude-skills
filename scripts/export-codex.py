"""Export a committed DTB snapshot into another repository for Codex Cloud."""

import argparse
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", "-C", ROOT, *args])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path, help="target Git checkout root")
    repo = parser.parse_args().repository.resolve()
    if not (repo / ".git").exists():
        parser.error("Expected the root of a Git checkout")
    dest = repo / ".agents/skills/dtb"
    if not dest.resolve().is_relative_to(repo) or dest.is_symlink() or dest.exists():
        parser.error(f"Need a new directory inside the checkout: {dest}")

    revision = git("rev-parse", "HEAD").decode().strip()
    files = git(
        "ls-tree",
        "-rz",
        "--name-only",
        revision,
        "--",
        "plugin.json",
        ".codex-plugin/plugin.json",
        "skills",
        "shared",
        "presets",
    )
    for name in files.decode().rstrip("\0").split("\0"):
        data = git("show", f"{revision}:{name}")
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.name == "SKILL.md":
            header, body = data.decode().removeprefix("---\n").split("\n---\n", 1)
            fields = header.splitlines()
            if "disable-model-invocation: true" in fields:
                policy = path.parent / "agents/openai.yaml"
                policy.parent.mkdir(exist_ok=True)
                policy.write_text("policy:\n  allow_implicit_invocation: false\n")
            portable = [s for s in fields if s.startswith(("name:", "description:"))]
            data = ("---\n" + "\n".join(portable) + "\n---\n" + body).encode()
        path.write_bytes(data)
    (dest / "REVISION").write_text(revision + "\n")
    print(f"Exported {revision} to {dest}")


if __name__ == "__main__":
    main()
