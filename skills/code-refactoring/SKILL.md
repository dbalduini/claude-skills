---
name: code-refactoring
description: Refactor code without changing its observable behavior, in small always-green steps, toward the repository's `CODESTYLE.md` and its presets (dtb docs in ~/.dtb), either the code the user names or the next group of `DIVERGENCES.md`. Run by the user as /dtb:code-refactoring.
argument-hint: "[<code to refactor> | empty = the next group of DIVERGENCES.md]"
disable-model-invocation: true
---

# Code refactoring

Only the procedure that makes a refactor safe. The target comes from the repository's dtb docs (`shared/docs.md`); the principles it applies (one concern per change, pin before refactoring, measure what complicates, the public surface is behavior) are in `principles.md`, which `CODESTYLE.md` names.

## Before touching code

- **Read the docs** (`python3 ${CLAUDE_SKILL_DIR}/../../hooks/dtb_docs.py path`). `CODESTYLE.md` and the presets it names are the target and `DIVERGENCES.md` the work list; `ARCHITECTURE.md` and `DOMAIN.md` say what must not break and what things are called.
- **No docs:** stop and tell the user to run `/dtb:init`. Without an agreed target, a refactor is your own taste. Out of date: say so, and check in the code that each row still holds before working on it; never update the docs beyond the rows below.
- **Say what it buys:** "This does X; afterwards Y is easier because Z." No clear gain, no refactor.
- **Find the checks** CI runs: the preset's *Checks*, `CLAUDE.md`/`AGENTS.md`, the CI config. Not guesses.

## Choosing the work

- **The user named the code:** that code, nothing else. A divergence you pass by is a row, not a ride-along.
- **"Fix the divergences," or no target:** the lowest-numbered group of `DIVERGENCES.md`. Say which group and how many rows, and start when the user agrees.
- **One group, one branch, one PR,** following `dtb:git`. A group too large for one reviewable PR (a 300-line function): propose the split before starting.
- **A group named `(behavior)`** changes observable behavior on purpose: the change goes in its own commit, with a test that pins the new behavior, and the PR says so.

## Steps

1. **Safety net.** The code under refactor needs tests that pin what it does today, even where that looks wrong. Write them first, green, in their own commit.
2. **Smallest behavior-preserving step,** then the checks. Green: commit. Red: revert that step; you know which one did it.
3. **Repeat.** Prefer the tool's automated refactorings (rename, extract, move, codemods) over hand edits.
4. **Rows when the PR is merged.** `DIVERGENCES.md` lives outside the repository, so the PR can't carry it: after the merge, remove the fixed rows, with the user's ok; leave the others and their numbers. A row that no longer holds (already fixed, rule misread) goes too, named in the PR.
5. **Hand off:** the why, the argument that behavior is unchanged, and before/after numbers if it touched performance.

## Stop

- **Asked only to read, explain or review:** report, don't refactor.
- **Scope grows** past the group or the code named: stop, say what you found and what more would take, and let the user choose.
- **No safety net** and the user doesn't want tests: say so; never refactor blind.

## Done

- Every check green, no new warnings.
- Behavior unchanged, or its change alone in a labeled commit.
- The group's rows gone from `DIVERGENCES.md` once the PR is merged.
