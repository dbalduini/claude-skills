# claude-skills

The `dtb` Claude Code plugin. Skills in `skills/<name>/SKILL.md`, style presets in `presets/codestyle/`, files several skills read in `shared/`. `drafts/` is local only and never committed.

## Rules

- **Everything in English:** skills, presets, README, commit messages, PR titles and bodies, the repo description. Conventional Commits, imperative, no final period (`feat(init): …`).
- **Public repository:** no name, path, code or detail of a private project or of work, not even as an example; invent generic ones (orders, invoices). No secret anywhere.
- **Git:** a branch and a PR; never push to `main` directly.

## Checks

```bash
claude plugin validate .
uv run --no-project --python 3.14 --with pytest python -B -m pytest -q skills/code-review/scripts/tests
uvx ruff check --line-length 100 skills/code-review/scripts && uvx ruff format --check --line-length 100 skills/code-review/scripts
```
