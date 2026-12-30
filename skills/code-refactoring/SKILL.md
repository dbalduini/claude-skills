---
name: code-refactoring
description: Refactor code without changing its observable behavior, in small always-green steps, toward the repository's `.dtb/CODESTYLE.md`. Use when the user asks to refactor, clean up, restructure, simplify or split code, or to fix the divergences of `.dtb/`, even without the word "refactor" (e.g. "this function is a mess", "reduce the duplication here"). Also when reviewing a diff only for structure.
---

# Code refactoring

Only the procedure that makes a refactor safe. The target comes from `.dtb/`; the principles it applies (one concern per change, pin before refactoring, measure what complicates, the public surface is behavior) are in `principles.md`, copied into `.dtb/CODESTYLE.md`.

## Before touching code

- **Read `.dtb/`.** `CODESTYLE.md` is the target and its *Divergences from the current code* the work list; `ARCHITECTURE.md`, `DOMAIN.md` and `GLOSSARY.md` say what must not break and what things are called.
- **No `.dtb/`:** stop and tell the user to run `/dtb:init`. Without an agreed target, a refactor is your own taste.
- **Say what it buys:** "This does X; afterwards Y is easier because Z." No clear gain, no refactor.
- **Find the checks** CI runs: the preset's *Checks*, `CLAUDE.md`/`AGENTS.md`, the CI config. Not guesses.

## Choosing the work

- **The user named the code:** that code, nothing else. A divergence you pass by is a row, not a ride-along.
- **"Fix the divergences," or no target:** the lowest-numbered group of *Divergences*. Say which group and how many rows, and start when the user agrees.
- **One group, one branch, one PR,** following `dtb:git`. A group too large for one reviewable PR (a 300-line function): propose the split before starting.
- **A group named `(behavior)`** changes observable behavior on purpose: the change goes in its own commit, with a test that pins the new behavior, and the PR says so.

## Steps

1. **Safety net.** The code under refactor needs tests that pin what it does today, even where that looks wrong. Write them first, green, in their own commit.
2. **Smallest behavior-preserving step,** then the checks. Green: commit. Red: revert that step; you know which one did it.
3. **Repeat.** Prefer the tool's automated refactorings (rename, extract, move, codemods) over hand edits.
4. **Rows in the same PR.** Remove the fixed rows from *Divergences*; leave the others and their numbers. A row that no longer holds (already fixed, rule misread) goes too, named in the PR.
5. **Hand off:** the why, the argument that behavior is unchanged, and before/after numbers if it touched performance.

## Stop

- **Asked only to read, explain or review:** report, don't refactor.
- **Scope grows** past the group or the code named: stop, say what you found and what more would take, and let the user choose.
- **No safety net** and the user doesn't want tests: say so; never refactor blind.

## Done

- Every check green, no new warnings.
- Behavior unchanged, or its change alone in a labeled commit.
- The group's rows gone from *Divergences*, in the same PR.
