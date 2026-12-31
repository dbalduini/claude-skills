# Principles

The base for every language. Language presets add tools and idioms, win where they are more specific, and are the only place a language is named.

## Governing principles

They override everything below and in the presets; between two of them, the first listed wins.

1. **Correct → Fast → Lean.** Correctness is never traded. Speed beats elegance: optimized code is welcome when measured and written per *For the AI that maintains it*. Lean is the least the reader must load (*Tokens vs. context*), not the fewest characters. Clear means clear to an AI, not pleasant to a human.
2. **One concern per change.** Behavior changes, refactors, and reformats go in separate commits. Anything beyond what the change needs is another change: no unrequested shims, flags, fallbacks, or edits outside the task.
3. **Simplicity.** An abstraction, layer, or option exists only when it pays for itself now. Use what the standard library or the project already has; inline a helper used once.
4. **The preset over the habit.** New code follows the presets even when the code around it doesn't; the gap is recorded under *Divergences from the current code* in `CODESTYLE.md`. Where the presets say nothing, match the code around it.

## Design

- **Composition over inheritance.** Inherit only for a real, stable is-a relationship.
- **SOLID as a guide, not a checklist.** Use it to name a design problem. Simplicity wins when they disagree: no interface with one implementation, no extension point for a change that hasn't come. The exception is the boundary: what touches the outside world has two implementations, the real one and the test fake.
- **Immutable by default.** Shared mutable state and mutation at a distance are bugs a reader of one slice can't see. Mutate explicitly, locally.
- **Fail loudly, handle at the edge.** No catch-all handlers, no defaults that hide a missing value. Errors propagate through the middle; the entry point (CLI, handler, job) turns them into a message that says what failed, why, and the next step.
- **A dependency costs more than a few lines.** Each one is supply-chain risk, upgrades, and code the reader can't see. Write the small thing yourself (a one-function package, a simple date parse); take a dependency only for what is hard to get right (crypto, protocols, complex formats).
- **Idiomatic code.** Write each language the way its community does; don't carry patterns over from another.
- **The public surface is behavior.** Exported names, APIs, serialized formats, flags, and config keys are contracts. Changing them breaks someone, even with every test green.
- **Code in English, never mixed.** Identifiers, comments, docstrings, and test names are English. Input and output are not code: what the program reads or writes may be in any language.

## For the AI that maintains it

Code is written, maintained, and reviewed mostly by LLMs. Write for a reader that sees a slice of the code and finds the rest by search.

- **Tokens vs. context.** The cost is what the reader must load to change something correctly, not the size of the file. Spend tokens where they save a lookup (full names, a short duplicate, a constraint comment); cut them where they add nothing the code doesn't already say.
- **Lean prose.** Docs, comments, and messages say each thing once, in the fewest words that leave no doubt.
- **Findable by search.** Searching a concept's `GLOSSARY.md` name lands where it lives. No name built at runtime; dispatch lists every case. No `Helper`, `Manager`, `Utils`: a name says what the thing is.
- **One term per concept,** the one in `GLOSSARY.md`, which gives each concept its English code name. A synonym hides half the code from a search.
- **Nothing implicit.** Behavior that depends on something not written where it happens (registration on import or by string, naming conventions, DI containers) is missed by the reader.
- **Explicit and local.** Full names, no clever one-liners. A function makes sense without the rest of the file; don't split a cohesive one into fragments the reader must reassemble.
- **Units that fit in context.** Group what changes together. The preset names the unit and when to split it.
- **Comments say what the code can't.** Constraints, external bugs, contracts with other systems, why the fast way was taken. A comment that restates the code wastes tokens. Notes to the reviewer go in the PR.
- **Ask the tool that knows.** Query the tool that owns the answer (history, dependencies, definitions, search) instead of scanning files into context. Generated files (lock files, snapshots, generated code) are never read whole. The preset lists its tools.

## Formatting

One standard per language, set by its preset (the canonical formatter, or a written guide where there is none) and enforced by a check locally and in CI. Formatting is never discussed in review.

## Clean code

- **Boy Scout Rule, within scope.** Improve only what the change touches, in its own commit before the change, in the same PR.
- **No dead code,** no commented-out code, no `TODO` without an issue.
- **Abstract what changes together.** Copies that change for the same reason become one; copies that change for different reasons stay apart. A short duplicate beats a jump to read.
- **Every name you use exists.** Check it in the code or the docs before using it.
- **Log to diagnose,** not to narrate.
- **Smells:** magic literals, boolean flags that fork a function. The preset sets the numeric limits (parameters, nesting, complexity) in its linter.

## Testing

Tests are a tool, not a goal. A test that earns its place stays.

- **Test what matters:** important business logic and known bugs. A bug that reached production gets a test that fails without the fix.
- **No test for its own sake:** no TDD by default, no coverage target.
- **Pin before refactoring.** Untested important logic gets a characterization test first.
- **Inject, don't mock.** Pass in what touches the outside world (network, disk, processes, clock, randomness) and give the test a fake. Needing a mock or a patch is a code smell: inject instead, as an object or a function parameter. The preset names what to avoid.
- **A test is fast, independent, repeatable, and asserts something real.** Slow tests are marked and out of the default run. A failing test is fixed in the code, never by weakening the test.
- **One way to know it's done:** the same deterministic checks locally and in CI.

## Performance

- **Fast by default.** Choose the right data structure and algorithm from the start; that is not premature optimization.
- **Measure what complicates.** An optimization that adds code or complexity needs a profile and a before/after benchmark, like for like, with both numbers in the PR.
- **Usual suspects:** N+1 queries, blocking I/O in async code, O(N²) on unbounded input, loading a whole stream, unsafe sharing across threads.

## Security

- **Don't trust the user, or any input.** A request, a CLI argument, a file, a header, an environment variable, a webhook, a queue message, another service's response and a model's output are all input. Validate everything at the boundary (type, shape, size, range), by allowlist. Never interpolate it into a shell command, SQL, a path, a template, a regex, or a CI workflow; pass it as a parameter. Validation on the client is convenience, not security.
- **Authorize on the server, every time.** Check who asks and what they may touch on each request, against the resource itself, not an id or a role the client sent.
- **Encode output for where it goes:** HTML, SQL, shell, a URL, a header, a log line. Errors that leave the process carry no stack trace, path, query, internal id or version.
- **Fail closed.** An error or a timeout in an authentication, permission or validation check denies. Secure by default: a new flag, endpoint or permission starts off.
- **No secret anywhere** outside an environment variable named by config. It leaks through:
  - code, config, tests, and commit messages;
  - logs, error messages, and output;
  - dumps of headers, config, the environment, or a whole object.

  Redact in the logger; scan with `gitleaks` before committing and in CI; rotate a leaked secret, don't just delete it.
- **Personal data (PI/PII) with extra care.** Keep only what is needed. Never in logs, errors, fixtures, or commit messages; masked in output; never shared with a third party the task doesn't need.
- **Least privilege.** No permission wider than the task.
- **Dependencies are code you run.** Versions locked in a lockfile, scanned for CVEs (`osv-scanner`) in CI, updated on a schedule; CI actions pinned by commit SHA. Fewer is safer.
