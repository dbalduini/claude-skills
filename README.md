# claude-skills

The `dtb` Claude Code plugin: the skills I use to code, in any project.

- `dtb:git`: Git conventions (Conventional Commits, a branch and a PR per session, immutable tags).
- `dtb:init`: builds a repository's `.dtb/` folder (glossary, domain, architecture and code style, on top of the presets in `presets/codestyle/`).
- `dtb:sync`: keeps `.dtb/` current from what came in since it was last written (merged PRs, fixes, review comments, preset changes), writing only the changes you approve.
- `dtb:code-refactoring`: refactoring without changing behavior, tests first and in small steps, toward `.dtb/CODESTYLE.md`; needs `/dtb:init` first.
- `dtb:code-review`: reviews a PR, a branch or the local diff against `.dtb/`, alone or with reviewers on other models, and posts only after your ok.
- `dtb:code-review-reply`: works through the review a PR received, checks each comment in the code, fixes what holds on the PR's branch and replies to every thread, after your ok.
- `dtb:security-audit`: audits a whole repository, its files, its whole Git history (every branch, pull request and stash) and its GitHub texts, for leaked secrets, personal and organization data (P0), agent data (P1) and vulnerabilities, against the presets' security principles, optionally with independent auditors on DeepSeek, Kimi and GLM; writes a standard Markdown report and changes nothing before your ok.
- `dtb:clean`: cleans the checkout after the work is merged: local branches whose PR was merged, their worktrees, stale remote refs and tool caches; asks before anything that might hold work.

## Install

### Claude Code

```
/plugin marketplace add dbalduini/claude-skills
/plugin install dtb@dtb
```

For cloud sessions and scheduled tasks, add the plugin to your account at claude.ai/customize/plugins.

### OpenCode

OpenCode reads the same `SKILL.md` files. Point `skills` at this repository's `skills/` folder in `~/.config/opencode/opencode.json`. Install the plugin in Claude Code first, then use its marketplace clone, so both run the same version:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "skills": ["~/.claude/plugins/marketplaces/dtb/skills"]
}
```

- **Names:** there is no `dtb:` prefix. Mention the skill in the prompt: `@init`, `@sync`, `@code-review 123`. Only `git` and `clean` load on their own; the others run when you call them.
- **Paths:** OpenCode doesn't fill in `${CLAUDE_SKILL_DIR}`, which some skills use; it means the folder of that skill's `SKILL.md`. If the agent can't find a file, tell it so.
- **Update:** `/plugin marketplace update dtb` in Claude Code.

## GitHub presets

`presets/github/` holds files to copy into any repository's `.github/`: `workflows/security.yml` (secrets in the whole history with gitleaks, dependency CVEs with osv-scanner, workflows with zizmor, code with semgrep; every action pinned by SHA) and `dependabot.yml` (weekly grouped updates, the actions included). `dtb:security-audit` reads their alerts and offers them where they are missing.

## References

The style presets (`presets/codestyle/`) build on:

- *Refactoring*, Martin Fowler.
- *Working Effectively with Legacy Code*, Michael Feathers.
- *Clean Code*, Robert C. Martin.
- *Clean Architecture*, Robert C. Martin.
- [Ultimate Go](https://github.com/ardanlabs/gotraining/tree/master/topics/go), Ardan Labs.
