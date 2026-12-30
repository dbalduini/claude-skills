---
name: git
description: Git conventions for every repository. Load before the first Git or PR operation of the session, including status, history and diff queries, and work with branches, commits, pushes and merges.
---

# Git

A repository's own conventions (in `CLAUDE.md`, `AGENTS.md` or a project `git` skill) win over these.

- **Language:** commit messages and PR text in the repository's language: what `CLAUDE.md`/`AGENTS.md` says, else that of its recent commits (`git log -20 --format=%s`), else English.
- **[Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):** `type(scope): description`, or `type: description` when a scope doesn't help. Pick the type by purpose (`feat`, `fix`, `docs`, `refactor`, `test`, `ci`, `chore`). A short description, imperative, no final period. Automations' commits too.
- **A branch per session,** and a PR to the main branch, or reuse that branch's PR.
- **Never push directly to the main branch.**
- **After the PR is merged,** go back with `git switch <main>` and sync with `git pull --ff-only origin <main>`. If that can't happen without touching local changes, keep them and report the block.
- **Never move or delete an existing tag.**
