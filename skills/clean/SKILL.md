---
name: clean
description: Clean up a repository's checkout after its work is merged. Removes local branches whose PR was merged, the worktrees of those branches, stale remote refs and tool caches, after looking at each one, and asks before touching anything that might hold work. Run by the user as /dtb:clean in the repository.
argument-hint: "[branches | worktrees | caches | empty = all three]"
disable-model-invocation: true
---

# clean

Leaves the checkout with `main` (the main branch), the worktrees still in use and the files the repository needs. The call is the user's go-ahead for what the rules below mark **safe**; everything else is listed and asked about, and stays until the user answers.

Use the tools in `${CLAUDE_SKILL_DIR}/../../shared/tools.md` (`git`, `gh`, `eza`, `rg`).

## Never

- **Never removes work that exists nowhere else:** uncommitted changes, untracked files, commits that are not in the main branch and not in a merged PR, stashes. Those are listed and asked about, one by one.
- **Never removes an environment or local data,** even when it is ignored: `.venv/`, `node_modules/`, `.env*`, local databases and data folders. Other sessions may run in the same checkout; recreating an environment is the user's call.
- **Never touches the main branch, the current branch, a tag, or a remote branch** other than pruning refs whose branch is already gone on the remote.
- **Never** `git clean -X`, `git reset --hard`, `git stash drop`, or a glob `rm`. Every removal names its path.

## 1. Look

From the repository root (`git rev-parse --show-toplevel`), on whatever branch the checkout is: never switch it, since another session may be working there. The current branch is kept; if it is the main branch and the checkout is clean, bring it up to date with `git pull --ff-only origin <main>`.

```bash
git fetch --prune origin
git branch -vv
git worktree list --porcelain
git status --ignored --short
git stash list
```

For each local branch other than the main branch, find its PR: `gh pr list --state all --head <branch> --json number,state,mergedAt`. Without `gh`, use only git and say that merged PRs were not read.

## 2. Sort

**Branches.** Safe: the branch's PR is `MERGED` and the branch has no commits after the PR's last commit (`gh pr view <n> --json headRefOid`, then `git log --oneline <headRefOid>..<branch>` is empty). Squash merges make `git branch --merged` miss these, so the PR decides, not the graph. Asked about: no PR, a closed unmerged PR, an open PR, or commits after the merged head.

**Worktrees.** Safe: its branch is safe and `git -C <path> status --short` is empty. Asked about: changes, untracked files, or a branch that isn't safe. A worktree whose folder is gone is pruned (`git worktree prune`). An empty folder left where worktrees lived (`eza -a <folder>` shows nothing) is removed with `rmdir`.

**Ignored files** (`!!` lines of `git status --ignored`). Safe: a tool's cache, rebuilt on its next run and holding no state: `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/`, `.coverage`, `htmlcov/`, `.eslintcache`, `node_modules/.cache/`, `.turbo/`, `.next/cache/`. Kept: environments and local data (see *Never*). Asked about: everything else, build outputs included (`dist/`, `build/`, `target/`): they may be what someone is about to ship or test.

The argument narrows the run to one of the three; empty runs them all.

## 3. Show, then remove

Show one table before removing anything:

```
| item                        | kind     | decision | why                              |
| feat/invoice-export         | branch   | remove   | PR #41 merged, nothing after it  |
| ../app-invoice-export       | worktree | remove   | branch merged, no changes        |
| spike/retry                 | branch   | ask      | no PR, 2 commits not in main     |
| .pytest_cache/              | cache    | remove   | pytest's cache                   |
| .venv/                      | env      | keep     | environment                      |
```

Then remove the safe rows, worktrees before their branches:

```bash
git worktree remove <path>
git branch -D <branch>
rm -rf <path>
```

`-D` is needed after a squash merge and is safe only because step 2 checked the PR. Ask about the `ask` rows in one question that names each item and what would be lost.

## 4. Report

In the agent's language: what was removed, by kind; what was kept and why; what is waiting on the user's answer. End with the state after the run (`git branch`, `git worktree list`, `git status --ignored --short`) so the user sees it clean.
