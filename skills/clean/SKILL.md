---
name: clean
description: Clean up a checkout after its work is merged: local branches whose PR was merged, their worktrees, stale remote refs and tool caches. Asks before anything that might hold work. Use when the user asks to clean up the repository, its branches, worktrees or caches, or runs /dtb:clean.
---

# clean

Look first: `git fetch --prune`, `git branch -vv`, `git worktree list`, `git status --ignored --short`, and each branch's PR with `gh pr list --state all --head <branch>`.

**Remove:**
- A branch whose PR is merged, with no commits after the PR's head (`git branch -D`: squash merges fool `--merged`).
- Its worktree, if `git status` there is clean; `git worktree prune`; an empty worktree folder.
- Tool caches, rebuilt on the next run:
  - Python: `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/`
  - Node: `node_modules/.cache/`, `.eslintcache`, `.turbo/`, `.next/cache/`, `.parcel-cache/`
  - Java, Scala: `.gradle/`, `.scala-build/`
  - C, C++: `.cache/clangd/`, `.ccache/`
  - Rust: none apart from `target/`, a build output (ask)
  - Go: none in the repo; never `go clean -cache` or `-modcache`, which empty them for every project

**Ask first:** a branch with no PR or unmerged commits, a worktree with changes, stashes, build outputs (`target/`, `build/`, `dist/`, `out/`, `cmake-build-*/`) and IDE indexes (`.bsp/`, `.bloop/`, `.metals/`): costly to rebuild, and a build may be what someone is about to ship.

**Never:** the main or current branch, a switch of branch, environments (`.venv/`, `node_modules/`), `.env*`, local data, `git clean -X`, a glob `rm`.

Show the list (remove, keep, ask) before removing, then report what is left.
