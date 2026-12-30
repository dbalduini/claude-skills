---
name: code-refactoring
description: Refactor code in any programming language to improve its structure without changing observable behavior, following a tests-first, small-steps discipline. Use this whenever the user asks to refactor, clean up, restructure, simplify, or improve the internal quality of existing code, or to prepare messy code before adding a feature or fixing a bug — even when they don't say the word "refactor" (e.g. "this function is a mess", "make this readable", "split this module", "reduce the duplication here"). Also use when reviewing a diff or PR specifically for structural quality and refactoring opportunities.
---

# Code Refactoring

Refactoring improves the internal structure of code **without changing its observable behavior**. This skill is only the discipline that makes that safe. What good code looks like comes from the repository's `.dtb/`.

## Read the repository first

- **`.dtb/CODESTYLE.md`** is the style to refactor toward: the presets (principles and the repo's languages) plus the repository's rules. Its *Divergences from the current code* section is the work list: each entry is a place where the code still follows another rule than the preset.
- **`.dtb/ARCHITECTURE.md`**, **`.dtb/DOMAIN.md`** and **`.dtb/GLOSSARY.md`** say what must not break and what things are called. Read them before moving code across modules or renaming.
- **No `.dtb/`:** stop and tell the user to run `/dtb:init` first. Without it there is no agreed target, and a refactor toward your own taste is churn.

## Working the Divergences list

When the user asks to fix the divergences, or to refactor with no target of their own:

1. Take the lowest-numbered group of *Divergences from the current code*. Say which one and how many rows it has, and start when the user agrees.
2. One group, one branch and one PR, following `dtb:git`. A group named `(behavior)` changes observable behavior: say so in the commit and the PR.
3. A row that no longer holds (the code was already fixed, or the rule was misread) is removed and named in the PR description.
4. In the same PR, remove the group's rows from the table. Leave the other rows and their numbers as they are.

## Behavior preservation

Same inputs, same outputs, same side effects, same errors, as seen from outside. The public surface (exported names, APIs, serialized formats, flags, config keys) is behavior even when every test stays green. If behavior should change, that is a separate commit, described as such: keeping the two apart is what makes a refactor safe to review and to revert.

When the code isn't shaped right for a change you need, refactor it into shape first, in its own commit, then make the change.

## Workflow

1. **Explain first.** State what the code does now and what the refactor buys: "This does X; afterwards Y is easier because Z." No clear benefit, no refactor.
2. **Find the real checks.** Use the commands CI runs (from `CLAUDE.md`/`AGENTS.md`, the manifest, the CI config), not guesses.
3. **Secure the safety net.** The code under refactor needs trustworthy tests. If it has none, pin its current behavior with characterization tests (snapshot or golden files are often cheapest), even where that behavior looks wrong, and get them green before touching the structure. Fixing wrong behavior is a later, separate change.
4. **Smallest behavior-preserving step,** then run tests, type checker and linter. Green: commit. Red: you know which step did it; revert it.
5. **Repeat** in small green steps. Prefer the tool's automated refactorings (language server rename, extract, move, codemods) over hand edits.
6. **Benchmark** before and after if the work touches performance, like for like.
7. **Hand off** with a description of the why, the behavior-preservation argument and any numbers. A large refactor goes as a planned series, each step reviewable on its own.

For a whole module: understand how the parts fit and what depends on what, state the plan, then refactor part by part rather than in one big bang.

## Stop conditions

- **Asked only to read, explain or review:** report the opportunity, don't refactor.
- **Unrelated refactors** don't ride along with a feature or a fix.
- **Scope balloons** past what you set out to do: stop, describe what you found and what a larger cleanup would take, and let the user choose.
- **No safety net** and the user doesn't want tests: say so and let them decide; never refactor blind.

## Done

- Tests, type checker, linter and formatter pass, with no new warnings.
- Observable behavior is unchanged, or its change sits in its own labeled commit.
- Divergences you removed are gone from `.dtb/CODESTYLE.md`'s *Divergences from the current code*, in the same change.
- Any performance claim has before/after numbers.
