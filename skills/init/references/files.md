# The dtb docs of a repository

Five files in `~/.dtb/repos/<owner>/<repo>/` (see `shared/docs.md`), plus the workspace's map. Every skill reads them when it needs them, so each one says each thing once and only what belongs to it. When something fits two files, the table below decides.

| File | Holds | Doesn't hold |
| --- | --- | --- |
| `ARCHITECTURE.md` | *Units* (what each is for, who it talks to, what must not break, where it runs), *Layers*, *Integrations*, *Where to change*, *Flows*, *Technical invariants*. | Style; commands (they stay in `CLAUDE.md`/`AGENTS.md`); domain rules. |
| `DOMAIN.md` | *Vocabulary* (only ambiguous terms, or ones the code names differently), *Models*, *Lifecycle*, *Rules* (domain invariants). | Technical invariants (→ `ARCHITECTURE.md`); generic programming terms. |
| `CODESTYLE.md` | The presets that apply, by path, and the repository's own rules on how code and tests are written. | The presets' text; architecture; domain; workflow (commits, branches, PRs, releases: `CLAUDE.md`/`AGENTS.md` and `dtb:git`). |
| `DIVERGENCES.md` | The work list: what the code or the docs do against a rule, grouped one PR per group. | Rules (→ `CODESTYLE.md`). |
| `CARD.md` | What the repository exposes and consumes, where it runs, its focus and its workspace. | Prose about how it works (→ `ARCHITECTURE.md`). |

## Resolution

**Describe the system at the resolution of a unit, not of a file.** A unit is a package, service or app: a top-level package in a small repository, a workspace member in a monorepo. What Claude finds with one `rg` or `ls` stays out: a table of files and their symbols, an import graph, a list of the endpoints or commands the code already lists. A file or symbol name goes in only when it is a contract, the place where a rule or invariant is enforced, or a coupling the code doesn't show.

- **Focus:** the units the user works in (`CARD.md`, *Focus*) get depth: internal flows, local invariants, *Where to change*, known pitfalls. Every other unit gets 5 to 10 lines.
- **Budget:** about 500 lines per file. Over it, cut first what can be derived from the code, then shorten the units outside the focus.
- **Language.** Write in the language the agent's instructions set; the skill never picks one. Keep the section headings below in English as written: other skills look them up by name. `CODESTYLE.md` and `DIVERGENCES.md` are all in English: they are about code, and code is in English. Code names are always as they are in the code.
- **Based on.** Each file ends with `<!-- dtb: based on <full commit hash> -->`, the `git rev-parse HEAD` the study read. Each unit block of `ARCHITECTURE.md` carries `<!-- dtb: unit <path> based on <full commit hash> -->` under its heading, so the hook and `sync` work per unit.

## ARCHITECTURE.md

```markdown
# Architecture

<One paragraph: the shape of the system.>

## Units

### orders/
<!-- dtb: unit orders based on <hash> -->
Owns orders from cart to delivery; the only writer of the `orders` tables.
- In: `POST /orders` from `web/checkout` (contract: `orders/openapi.yaml`).
- Out: publishes `order.placed` (schema `schemas/order_placed.json`), consumed by `invoices/` and acme/shipping.
- Must not break: an order is charged at most once (`orders/payment.py`: `charge`, idempotency key).
- Runs on: the `api` service; deployed by `.github/workflows/deploy.yml`.

## Layers

From the bottom up; a unit may import only from its own layer or below.

1. **<Layer>:** <units>. <What they may import.>

Forbidden, and why:

- **<Edge that must not exist>.** <Why: a cycle, an optional extra, a boundary.>

Exceptions that exist today: <lazy imports, known cycles>. External services: <what the code calls, and where>.

## Integrations

<A Mermaid flowchart of the repository, its neighbors in the workspace and where each runs.>

- **<Neighbor>** · <we consume | consumes us> · <how: HTTP, event, package, CLI, release asset, file> · contract: <where it is defined> · at: <file:line in their code> · breaks if: <the change that breaks it>.

### Where it runs

<Environments, how code gets there (pipeline), where configuration and secrets come from.>

### Not found

<What the study could not settle: a consumer not located, a deploy not found. Never a guess.>

## Where to change

Only couplings the code doesn't show, each path checked:

- **<Kind of change>:** <every place that must change with it, and why>.

## Flows

<The main flows that cross units, step by step or as Mermaid sequence diagrams; copy the existing ones.>

## Technical invariants

1. **<Invariant>.** <Why, and where it is enforced: `path`: `symbol`.>
```

- *Layers* are checked against the imports (`rg '^(from|import) '` or the language's equivalent), not taken from existing prose: a doc that says otherwise is a row of `DIVERGENCES.md`. They are written as rules, never as an edge-by-edge graph.
- *Integrations* come from the cross-reference of `CARD.md` files (`init`, step 4), never from memory of what the repository probably talks to.
- *Where to change* holds nothing the layout already says ("a command goes in `cli.py`"): only the second place that must change and nothing in the code points to ("the gate must refuse what `add` refuses"; "a renamed release asset breaks the consumer's installer").

## DOMAIN.md

```markdown
# Domain

<One paragraph: what the system is about, in domain words.>

## Vocabulary

| Term | Code | Meaning |
| --- | --- | --- |
| pedido | `Order` | What a customer bought, from cart to delivery. Avoid: "compra", "venda". |

- <Where prose and code use different words for one concept, and which to use where: "dar baixa" in prose, `settle` in code.>
- Not in the code: <words that belong to someone else and must not enter the code>.

## Models

- **<Entity>** (`CodeName`, `path`): <one line: what it is and the attributes rules depend on>.

## Lifecycle

<States and transitions of the models that have them, with what triggers each and where in the code. A Mermaid `stateDiagram-v2` is fine.>

## Rules

1. **<Rule in one line>.** <Why, and where it is enforced: `path`: `symbol`.>
```

- *Vocabulary* holds a term only when it is ambiguous, when prose and code name it differently, or when a synonym must be avoided. A term whose code name says it all stays out.
- Domain rules are about the things the system models ("an order is never charged twice"); rules about how the code is built go in `ARCHITECTURE.md`. A repository with little domain (a tool, a library) gets a short `DOMAIN.md`, not an invented one.

## CODESTYLE.md

```markdown
# Code style

The dtb presets that apply, then this repository's rules. Where a repository rule and a preset conflict, the preset wins.

Presets: `presets/codestyle/principles.md`, `presets/codestyle/python.md`

# Repository rules

## <Area>

- **<Rule>.** <Where it comes from: instructions file, CI, linter config, a pattern the code follows consistently.>

<!-- dtb: preset principles.md sha256 <hash> -->
<!-- dtb: preset python.md sha256 <hash> -->
<!-- dtb: based on <hash> -->
```

- **The presets are named, not copied:** `principles.md` always, then `<language>.md` for each language the repository maintains whose preset exists and is not empty. The hook prints their absolute paths in every session, and the skills read them from the plugin root, so they are never stale. Languages come from the files and the manifests (`rg --files | rg -o '\.[a-z0-9]+$' | sort | uniq -c`), not vendored or generated files. A language with no preset, or an empty one, is a gap for the report.
- **The `sha256` lines** (`shasum -a 256 <preset>`) let `sync` tell that a preset changed since the code was last checked against it.
- **Repository rules:** only how this repository's code and tests are written, and only what the presets don't cover: the language of docstrings and user-facing messages, the domain error base class, the output format of a CLI, a test fixture convention. A rule the presets state is not repeated. A rule that contradicts a preset does not go here: the preset wins, always, and it becomes a row of `DIVERGENCES.md` and a conflict in the report.

## DIVERGENCES.md

The work list that `dtb:code-refactoring` executes, one group per PR. A row is anything the code or the docs do against a rule: a preset, a repository rule, or a doc the code contradicts. Each row is actionable:

```markdown
# Divergences from the current code

| # | Group | Rule | What the code does | Where |
| --- | --- | --- | --- | --- |
| 1 | ruff: enable the preset rules and fix what they find | Narrower rule set (`python.md`, *ruff*) | `select` lacks `FBT`, `PLR2004` | `pyproject.toml`: `[tool.ruff.lint]` |
| 2 | tests: inject instead of patching | Inject, don't patch (`python.md`, *Idioms*) | `monkeypatch` of environment variables | `tests/payments/test_gateway.py` |
| 3 | docs: fix the architecture doc | Doc contradicted by the code | Says `orders/` depends only on `catalog`; `orders/checkout.py` imports `payments` | `docs/architecture.md`, *Modules* |

<!-- dtb: based on <hash> -->
```

- **Group:** what one PR does, named as its title would be. Rows of a group are fixed together.
- **#:** the order to run the groups in. What makes later work safe goes first: tests that pin behavior before the refactor they protect, a rename before the code that uses the new name. A linter rule goes in the same group as the fixes for what it finds, so the group's PR ends with the linter green. A group that changes observable behavior (a message's text, an output format) ends its name with `(behavior)`.
- Find them by checking the presets against the code with searches, not by impression: the linter config against the preset's (a narrower rule set is a divergence), `rg` for the patterns the presets forbid (mocks and patches, bare `except`, `print` outside entry points, mutable defaults, wildcard imports, function-level imports, `datetime.now()` hidden in logic, dead or commented-out code, `TODO` without an issue), the layout and the module structure. In a monorepo, only the focus units are searched. An empty table means you looked and found none; say so.

## CARD.md

What other repositories' `init` reads to find the connections, so it stays short and literal:

```markdown
# acme/orders

<!-- dtb: workspace work -->
<!-- dtb: focus orders invoices -->

## Exposes

- http `POST /orders`, `GET /orders/{id}` (`orders/openapi.yaml`)
- event `order.placed` (`schemas/order_placed.json`)
- package `acme-orders-client` (`clients/python/pyproject.toml`)
- cli `orders-admin`: `export`, `replay` (`orders/cli.py`)

## Consumes

- http `POST /invoices` of acme/billing (`orders/billing.py`)
- event `payment.settled` (`orders/consumers.py`)
- env `BILLING_URL`, `KAFKA_BROKERS` (`orders/settings.py`)

## Runs on

- the `api` service on Kubernetes, namespace `orders`; deployed by `.github/workflows/deploy.yml`

<!-- dtb: based on <hash> -->
```

- **Exposes** lists every surface another repository could use: routes, events and topics, packages, CLI commands and their JSON, release assets, config files a consumer writes, a reusable workflow or action. Each with the file that defines it.
- **Consumes** lists what this repository calls or reads from outside, with the name another repository would expose it under.
- **Focus** is the units the user confirmed in `init`; **workspace** is the one from `workspaces.toml`.

## The workspace map

`~/.dtb/<workspace>.map.md`, rebuilt from every `CARD.md` of the workspace at the end of each `init` and `sync`. It never needs a study of its own.

````markdown
# Map: work

```mermaid
flowchart LR
    orders["acme/orders"] -- "POST /invoices" --> billing["acme/billing"]
    billing -- "event invoice.paid" --> orders
    web["acme/web"] -- "POST /orders" --> orders
```

- **acme/web → acme/orders** · http `POST /orders` · at: `web/checkout/api.ts:42` · breaks if: a field of the request is renamed.
- **acme/billing → acme/orders** · event `invoice.paid` · at: `orders/consumers.py:18` · breaks if: the schema changes.

Not found: who deploys `acme/billing`.
Repositories with no CARD.md: acme/legacy-admin.
````
