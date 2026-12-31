---
name: clean
description: Clean up a checkout after its work is merged: local branches whose PR was merged, their worktrees, stale remote refs and tool caches. Asks before anything that might hold work. Run by the user as /dtb:clean.
disable-model-invocation: true
---

# clean

Look first: `git fetch --prune`, `git branch -vv`, `git worktree list`, `git status --ignored --short`, and each branch's PR with `gh pr list --state all --head <branch>`.

**Remove:**
- A branch whose PR is merged, with no commits after the PR's head (`git branch -D`: squash merges fool `--merged`).
- Its worktree, if `git status` there is clean; `git worktree prune`; an empty worktree folder.
- Tool caches: `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/`, `.eslintcache`, `node_modules/.cache/`.

**Ask first:** a branch with no PR or unmerged commits, a worktree with changes, stashes, build outputs.

**Never:** the main or current branch, a switch of branch, environments (`.venv/`, `node_modules/`), `.env*`, local data, `git clean -X`, a glob `rm`.

Show the list (remove, keep, ask) before removing, then report what is left.
