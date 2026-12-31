# The report

Every audit ends in one Markdown file with exactly these sections, in this order, so two reports, of two repositories or two dates, read and diff the same way. Write the headings and the text in the review language (`shared/voice.md`); keep the table columns, the IDs (`P0-1`) and the field names (`Where`, `What`) as they are here. A section with nothing to say keeps its heading and says so in one line ("Nothing to rotate."). Secrets are masked (`sk_l…(32)`); personal data and agent names are quoted, since the reader must find them.

````markdown
# Security audit: <repository>

| | |
| --- | --- |
| Commit | `<short sha>` on `<branch>`, <YYYY-MM-DD> |
| Scope | <n> files · <n> commits (<n> pull request heads, <n> local-only) · <n> stashes · <n> orphaned · GitHub: <n> pulls, <n> issues, <n> comments, <n> releases |
| Not covered | Actions logs, gists, deleted comments<; history cut at 40 MB> |
| Auditors | Claude (<model>)<; DeepSeek V4.1 Flash, 4 findings, US$ 0.03; Kimi K3.1 Pro failed: <reason>> |
| Sent outside | nothing<, or: the redacted tree, history and GitHub texts, to OpenRouter> |
| Verdict | **<clean / leaks / vulnerable>** · P0 <n> · P1 <n> · P2 <n> · P3 <n> (DO rows) |

## Summary

<Two to four sentences: the worst exposure, who can reach it, and what to do first.>

## Rotate now

- <service>: `<mask>`, <where>, <since when it is exposed>

## Findings

| # | P | Conf | Where | Finding | In | By | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P0-1 | P0 | 95% | `config/app.yaml:12` | Stripe live key `sk_l…(32)` | tree+hist | local, kimi | DO |
| P3-1 | P3 | 40% | `.gitignore` | `.env.*` not ignored | tree | deepseek | WON'T: below the gate |

### P0-1 · <one-line title>

- **Where:** `<path>:<line>`<, commit `<sha>`, pull request #<n>, <URL>>
- **What:** <the evidence, masked>
- **Risk:** <who can read or exploit it, and how>
- **Fix:** <the steps: rotate, remove from the tree, the history rewrite if it is the owner's call>
- **Principle:** <the one it breaks, from the presets' Security section, or "—">

<One such section for every DO row, in table order.>

## Repository protections

| Check | State |
| --- | --- |
| Security workflow (`presets/github/workflows/security.yml` or equivalent) | <yes / no / partial: which jobs> |
| Dependabot (`.github/dependabot.yml`) | <yes / no / ecosystems missing> |
| Secret scanning, push protection | <on / off / unknown> |
| Open alerts | Dependabot <n> · code scanning <n> · secret scanning <n> |

## History only

<Leaks that live only in past commits, pull request heads, stashes or orphaned objects: removing them needs a history rewrite (`git filter-repo`) and a force-push, the owner's call. Rotation comes first either way.>

## Discarded

| Finding | By | Why |
| --- | --- | --- |

## Not run

- <step>: <reason>
````

`In` is `tree`, `hist` (with the commit), `tree+hist`, `PR #n`, `stash`, `orphan` or `GitHub` (with the URL). `By` is `local` (the scripts and searches), `claude` (the orchestrator's own reading) and each auditor's short name. The verdict: `leaks` with any P0 or P1 DO row, `vulnerable` with a P2 DO row and no leak, otherwise `clean`.
