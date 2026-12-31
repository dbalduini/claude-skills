---
name: init
description: Create the `.dtb/` folder of a repository (GLOSSARY.md, DOMAIN.md, ARCHITECTURE.md, CODESTYLE.md) from a study of its code, docs, CI and history, and link it from CLAUDE.md. Run by the user as /dtb:init in the repository's root.
disable-model-invocation: true
---

# init

In Codex, resolve this SKILL.md to its real path first. Substitute its absolute
parent directory for `${CLAUDE_SKILL_DIR}` throughout this skill and its references
before running commands. Quote paths. Keep the target checkout as the working directory.

Creates `.dtb/` in the current repository: four files that the other `dtb` skills read instead of re-deriving the project every session. **That is all it does.** Everything outside `.dtb/` stays as it is, except a few links appended to `CLAUDE.md`/`AGENTS.md`.

```
.dtb/
├── GLOSSARY.md       the vocabulary: what each term means here and its English name in the code
├── DOMAIN.md         the domain models: entities, relations, lifecycle, rules
├── ARCHITECTURE.md   how the code is put together
└── CODESTYLE.md      how the code is written: the presets + what is specific to this repo
```

The plugin root is `${CLAUDE_SKILL_DIR}/../..`. Read the presets and `shared/` from there, every time: never from a copy in another repository, which may be stale.

## What it never does

- **Never cleans, moves, renames or removes anything outside `.dtb/`.** Content that already exists (`CLAUDE.md`, a root `ARCHITECTURE.md`, `SPEC.md`, `docs/…`) is *copied* into `.dtb/` and stays duplicated. Removing the duplication is a later, separate request from the user; doing it here would mix two decisions in one review.
- **In the current checkout:** no worktree and no new branch, even when the repository's instructions ask for one per task. Write the files there and report.
- **No commit, push or PR** in the target repository; committing follows `dtb:git`, with the user's ok.
- **No edits to code, `.claude/settings.json`, CI or anything else.** Problems found in the code are reported, not fixed.

## Steps

### 1. Preconditions

- Work from the repository root (`git rev-parse --show-toplevel`).
- Run `date +%T` at the start of steps 2, 4, 5, 6 and 7, and once at the end, to report how long each took.
- Find the agent instructions file: `CLAUDE.md`, else `AGENTS.md`. If `CLAUDE.md` only imports `AGENTS.md` (`@AGENTS.md`), the instructions live in `AGENTS.md`. **Neither exists:** stop and tell the user to run Claude Code's `/init` first; `.dtb/` complements those instructions, it doesn't replace them.
- Read `${CLAUDE_SKILL_DIR}/../../shared/tools.md` and use those tools (`rg`, `eza`, `git`).
- Note whether `.dtb/` already exists (step 3 depends on it), but study the repository either way.

### 2. Study the repository

Sources, all of them:

- **Code:** modules and their role, dependencies between them (imports), entry points, flows, patterns that repeat, domain types and their names.
- **Agent instructions** (`CLAUDE.md`/`AGENTS.md`), **README(s)**, **existing docs** (`ARCHITECTURE.md`, `SPEC.md`, `docs/`, subsystem READMEs, ADRs), including files that belong only to this project.
- **CI** (`.github/workflows/`, etc.) and the manifest (`pyproject.toml`, `Cargo.toml`, …): the real checks, linter config, languages and versions.
- **History:** `git log --oneline -50`, `git log --stat` on the main modules; it shows conventions, recent renames, fixes that hint at rules.

Ask the tool that knows (git, the package manager, `rg`) instead of reading files whole; never read lock files or generated files.

**Small repository:** study it yourself. **Large one** (several independent areas, or more source than fits comfortably in one context): be the orchestrator of a team. Give one agent per area (a top-level package or module group) and one agent for history + docs + CI. Each one gets the paths of its area, the format in `references/files.md`, and returns findings (terms, models, rules, module role and dependencies, style patterns, divergences, pending issues), each with the file and symbol it comes from, not file dumps. Merge their findings yourself and resolve overlaps.

While studying, keep two lists for the final message:

- **Pending issues:** violations of the repo's own rules or of the presets, and text that the code contradicts (a doc saying module A depends only on B while A imports C; a docstring naming something that no longer exists). They become rows of *Divergences*, so they outlive this session.
- **Origins:** which source file and section fed each new section.

### 3. If `.dtb/` already exists

1. Do the full study anyway (step 2).
2. Compare what you would write with the current `.dtb/` files.
3. Show the user the differences, per file, and ask whether to **replace** them.
4. **No** (or no answer): stop. Tell the user the repository can't be initialized while `.dtb/` holds other content, unless they run `/dtb:init` again and choose to replace it. Write nothing.

### 4. Write `.dtb/`

Write the four files following `references/files.md`, each ending with the `based on` line (`git rev-parse HEAD`), which has the format, what goes and what doesn't go in each file, and how to assemble `CODESTYLE.md` from the presets. Read it now.

The short version:

- **GLOSSARY.md:** one entry per concept, keyed by the English name the code uses for it.
- **DOMAIN.md:** fixed sections *Models*, *Lifecycle*, *Rules*.
- **ARCHITECTURE.md:** modules and their role, where each thing lives, dependencies, flows, technical invariants.
- **CODESTYLE.md:** `principles.md` and the presets of the repo's languages copied whole with `cat` (never retyped; if the copy is refused, stop and ask), then *Repository rules* (only how code and tests are written), then *Divergences from the current code*, all in English. **The preset always wins**, with no exceptions: a repo rule that contradicts it is not a repo rule, it becomes a divergence.

Copy existing content rather than paraphrasing it when it already says the right thing; duplication is expected (see *What it never does*).

### 5. Say each thing once

Read the four files together. A rule, invariant or definition that appears in more than one stays only in the file the table in `references/files.md` gives it; the others drop it or link to it (`see ARCHITECTURE.md, Technical invariants`). Duplication with files outside `.dtb/` is expected; inside `.dtb/` it is not.

### 6. Check every name

Every code name the four files cite (module, class, function, constant, file path, config key, CLI command), and every preset section cited in *Divergences* (`principles.md`, *Design*), must exist: check each one with `rg` (or `eza` for paths) before finishing. A name that doesn't exist misleads every skill that reads `.dtb/`. Fix the text, or, if an existing doc is the one that is wrong, keep the correct name and add the doc as a *Divergences* row.

### 7. Link from the agent instructions

Append to the instructions file found in step 1 (append only; change nothing that is there) a short section with plain Markdown links, one line each, and the note on keeping them current. Use the file's language. For example:

```markdown
## .dtb

- [`.dtb/GLOSSARY.md`](.dtb/GLOSSARY.md): the domain terms and their names in the code.
- [`.dtb/DOMAIN.md`](.dtb/DOMAIN.md): models, lifecycle and domain rules.
- [`.dtb/ARCHITECTURE.md`](.dtb/ARCHITECTURE.md): modules, dependencies, flows and technical invariants.
- [`.dtb/CODESTYLE.md`](.dtb/CODESTYLE.md): how code is written here; the preset wins over the habit.

To keep these files current, run `/dtb:sync`.
```

Links, never `@.dtb/...` imports: an import loads the four files into every session, and the skills read them only when they need them. If the section is already there, leave it.

### 8. Report

Show the user, in their language:

1. **What was created:** the four files and the lines appended to `CLAUDE.md`/`AGENTS.md`.
2. **Origins:** source file (and section) → new section, so the user sees what is now duplicated.
3. **The work list:** the groups of *Divergences* in order, one line each with its row count, none fixed. `dtb:code-refactoring` runs them one PR at a time.
4. **Conflicts with the preset:** each repo rule or habit that the preset overrode, and where it now sits under *Divergences from the current code*.
5. **Gaps:** languages in the repo with no preset (or an empty one), and anything you could not settle.
6. **Time per step:** from the `date` marks, so the slow step is visible.
7. **Next step:** review `.dtb/`, then commit it on a branch, following `dtb:git` and the repository's own rules, when the user says so.
