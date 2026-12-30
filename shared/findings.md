# Findings

How a finding is weighed, by `code-review` and `code-review-reply`.

## Priority

- **P0, wrong result or a break:** a local bug, corrupted or lost data, a crash on a real input, a consumer broken, a rule of `.dtb/DOMAIN.md` or an invariant of `.dtb/ARCHITECTURE.md` broken, a secret in the diff, CI red.
- **P1, fix before merge:** nothing is wrong yet, but it will cost: performance on the usual suspects, thread safety, a new mechanism beside one that already does the same, dead code, overengineering, new code against `.dtb/CODESTYLE.md` (including new code that copies a listed divergence instead of the preset), new behavior without a test where the repository requires one.
- **P2, a nit on the change:** naming, readability, a comment a better name would replace, a docstring's form, a log line's shape, a `.dtb/GLOSSARY.md` term used with another meaning.
- **P3, clean code:** duplication, magic literals, signatures, nesting. Never inline: one batched summary. Skipped when the change already has 10 or more P0–P2 findings.
- **Structure without `.dtb/`:** a change that moves modules or brings a new domain term without updating `.dtb/ARCHITECTURE.md` or `.dtb/GLOSSARY.md` is a P2.

## Confidence

The probability, 0–100%, that the user would post this after reading the code. Lower it when the code path wasn't run, the rule is ambiguous, or the finding depends on data that wasn't looked at.

**Gate:** P0 ≥ 70%, P1 ≥ 80%, P2 ≥ 90%, P3 ≥ 90%. Below the gate the finding is WON'T, still shown. At most about 10 posted comments: all P0, then the most confident P1, and the rest folded into the summary.

## DO / WON'T

Every finding ends as **DO** (post it, or fix it) or **WON'T** (show it, don't act), with the reason for a WON'T: below the gate, pre-existing, out of scope, taste.

## Scope and pre-existing

A finding anchors on a line the change added or changed, or on behavior the change newly causes. `git blame` decides: a line from an older commit is **pre-existing**, listed apart and never posted or fixed. The one exception is a pre-existing P0 that the change makes worse or newly reachable: post it, and say it predates the change.
