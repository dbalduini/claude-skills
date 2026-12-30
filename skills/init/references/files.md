# The four files of `.dtb/`

Every skill reads these files when it needs them, so each one says each thing once and only what belongs to it. When something fits two files, the table below decides.

| File | Holds | Doesn't hold |
| --- | --- | --- |
| `GLOSSARY.md` | One entry per term: what it means here, its English code name, where it appears in the code, synonyms to avoid; where prose and code use different words. | Generic programming terms; rules. |
| `DOMAIN.md` | *Models* (each entity: what it is, attributes that matter, relations, where it is in the code), *Lifecycle* (states and transitions), *Rules* (domain invariants). | Loose definitions (→ `GLOSSARY.md`); technical invariants (→ `ARCHITECTURE.md`). |
| `ARCHITECTURE.md` | Modules and their role, where each thing lives, dependencies, flows, technical invariants. | Style; commands (they stay in `CLAUDE.md`/`AGENTS.md`). |
| `CODESTYLE.md` | The presets copied whole, the repository's own rules on how code and tests are written, the divergences of the current code. | Architecture; domain; workflow (commits, branches, PRs, releases: they stay in `CLAUDE.md`/`AGENTS.md` and `dtb:git`). |

**Language.** Write in the language the repository uses for its docs (its instructions file usually says; otherwise the README's language). Keep the section headings below in English as written: other skills look them up by name. `CODESTYLE.md` is all in English, its own sections included: it is about code, and code is in English. Code names are always as they are in the code. Code whose language breaks the presets (a name or comment in another language) is a divergence, fixed later in its own PR, never here.

**Based on.** Each file ends with `<!-- dtb: based on <full commit hash> -->`, the `git rev-parse HEAD` the study read, so a later update can diff from there.

**Every claim points to the code.** A model, a rule, a module, a divergence: each names the file and symbol where it lives, so the reader can jump there with one search.

## GLOSSARY.md

```markdown
# Glossary

<One line: what this file is and which document is the formal source, if any (e.g. SPEC.md).>

## <Area>

| Code | Term | Where | Meaning |
| --- | --- | --- | --- |
| `Order` | pedido | `orders/models.py` | What a customer bought, from cart to delivery. Avoid: "compra", "venda". |

## Prose and code

- <Where prose and code use different words for the same concept, and which one to use where.>
  e.g. "dar baixa" in prose, `settle` in code.

## Not in the code

- <Words that belong to someone else (a consumer, a product name) and must not enter the code.>
```

- **Code** is the identity of the entry: the English name the code uses (type, module, function, constant, config key). A concept with no name in the code yet gets `—` and goes to the pending issues if it should have one.
- **Term** is the word the docs and the team use, in the docs' language.
- Group by area of the domain, not alphabetically; a term appears once.

## DOMAIN.md

```markdown
# Domain

<One paragraph: what the system is about, in domain words.>

## Models

### <Entity> (`CodeName`)

- **What:** <one or two lines>.
- **Attributes that matter:** <the ones rules depend on>.
- **Relations:** <to other models>.
- **Where:** `path/module.py`: `CodeName`.

## Lifecycle

<States and transitions of the models that have them, with what triggers each transition and where in the code. A Mermaid `stateDiagram-v2` is fine.>

## Rules

1. **<Rule in one line>.** <Why, and where it is enforced: `path`: `symbol`.>
```

Domain rules are about the things the system models ("an order is never charged twice"); rules about how the code is built ("the domain layer imports no web framework") go in `ARCHITECTURE.md`. A repository with little domain (a tool, a library) gets a short `DOMAIN.md`, not an invented one.

## ARCHITECTURE.md

```markdown
# Architecture

<One paragraph: the shape of the system.>

## Modules

| Path | Role |
| --- | --- |

## Dependencies

<Who imports whom, and the allowed direction. Optional extras, lazy imports, external services.>

## Flows

<The main flows, step by step or as Mermaid diagrams; copy the existing ones.>

## Technical invariants

1. **<Invariant>.** <Why, and where it is enforced.>
```

Dependencies are checked against the imports (`rg '^(from|import) '` or the language's equivalent), not taken from existing prose: a doc that says otherwise is a pending issue.

## CODESTYLE.md

Assemble it in this order:

1. **Header,** two lines written by you:

   ```markdown
   # Code style

   The `dtb` presets copied whole (<list of files>), then this repository's rules and the divergences of the current code. Where a repository rule and a preset conflict, the preset wins.
   ```

2. **The presets, copied byte for byte with `cat`**, never retyped: retyping costs about 10k output tokens, takes minutes and can drift.
   - `principles.md`, always;
   - then `<language>.md` for each language the repository uses, if that preset exists in `presets/codestyle/` and is not empty.

   One `cat` with every preset, in order, and absolute paths (resolve `${CLAUDE_SKILL_DIR}/../..` first). No `{ …; }` group, `$var` or `&&` chain: Claude Code refuses to check those, and a path outside the repository needs the user's approval, which one simple command lets them give once.

   ```bash
   cat /abs/plugin/presets/codestyle/principles.md /abs/plugin/presets/codestyle/python.md >> .dtb/CODESTYLE.md
   ```

   **If the copy is refused or fails, stop:** tell the user the command and why it is needed, and wait. Never write the presets with Write or Edit instead.

   Languages come from the files and the manifests (`rg --files | rg -o '\.[a-z0-9]+$' | sort | uniq -c`), counting code the repository maintains, not vendored or generated files. A language with no preset or an empty one is a gap for the report.

3. **`# Repository rules`:** only rules on how this repository's code and tests are written, and only what the presets don't cover, each rule with where it comes from (instructions file, CI, linter config, a pattern the code follows consistently). Examples: the language of docstrings and of user-facing messages, the domain error base class, the output format of a CLI, a project-specific test fixture convention.
   - A rule the presets already state is not repeated.
   - A rule that contradicts a preset does **not** go here: the preset wins, always, even against the team's convention. It goes to the divergences and to the report's conflicts.

4. **`# Divergences from the current code`:** the work list that `dtb:code-refactoring` executes, one group per PR. A row is anything the code or docs do against a rule: a preset, a repository rule, or a doc the code contradicts (the pending issues found while studying). Each row is actionable:

   ```markdown
   | # | Group | Rule | What the code does | Where |
   | --- | --- | --- | --- | --- |
   | 1 | ruff: enable the preset rules and fix what they find | Narrower rule set (`python.md`, *ruff*) | `select` lacks `FBT`, `PLR2004` | `pyproject.toml`: `[tool.ruff.lint]` |
   | 2 | tests: inject instead of patching | Inject, don't patch (`python.md`, *Idioms*) | `monkeypatch` of environment variables | `tests/payments/test_gateway.py` |
   | 3 | docs: fix ARCHITECTURE.md | Doc contradicted by the code | Says `orders/` depends only on `catalog`; `orders/checkout.py` imports `payments` | `docs/architecture.md`, *Modules* |
   ```

   - **Group:** what one PR does, named as its title would be. Rows of a group are fixed together.
   - **#:** the order to run the groups in. What makes later work safe goes first: tests that pin behavior before the refactor they protect, a rename before the code that uses the new name. A linter rule goes in the same group as the fixes for what it finds, so the group's PR ends with the linter green. A group that changes observable behavior (a message's text, an output format) ends its name with `(behavior)`.

   Find them by checking the presets against the code with searches, not by impression: the linter config against the preset's (a narrower rule set is a divergence), `rg` for the patterns the presets forbid (mocks and patches, bare `except`, `print` outside entry points, mutable defaults, wildcard imports, function-level imports, `datetime.now()` hidden in logic, dead or commented-out code, `TODO` without an issue), the layout and the module structure. An empty table means you looked and found none; say so.
