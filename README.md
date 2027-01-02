# claude-skills

The `dtb` Claude Code plugin: the skills I use to code, in any project.

- `dtb:git`: Git conventions (Conventional Commits, a branch and a PR per session, immutable tags).
- `dtb:init`: writes a repository's docs in `~/.dtb/repos/<owner>/<repo>/` (architecture, domain, code style on top of the presets in `presets/codestyle/`, the divergences to fix, and a card of what it exposes and consumes), at the resolution of units with depth where you work, cross-referenced with the other repositories of its workspace and with your agent's memory.
- `dtb:sync`: brings those docs up to date, unit by unit, from what came in since (merged PRs, fixes, review comments, changed contracts and consumers, preset changes, your agent's new notes), writing only the changes you approve. It is costly, so it runs only when you type it.
- `dtb:code-refactoring`: refactoring without changing behavior, tests first and in small steps, toward the repository's `CODESTYLE.md`, one group of `DIVERGENCES.md` per PR; needs `/dtb:init` first.
- `dtb:code-review`: reviews a PR, a branch or the local diff against the repository's docs and the consumers they list, alone or with reviewers on other models, and posts only after your ok.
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

## Files outside the repository

The skills write only under `~/.dtb/`, never in the repositories:

```
~/.dtb/
├── workspaces.toml             your workspaces: where their checkouts are, their org, their agent's memory
├── <workspace>.map.md          how the repositories of a workspace connect
├── repos/<owner>/<repo>/       a repository's docs, shared by all its checkouts and worktrees
└── skills/<skill>/             each skill's working folders (work.XXXXXX, removed when the run ends) and reports
```

```toml
# ~/.dtb/workspaces.toml
[work]
roots = ["~/work/*"]
org = "acme"                # optional: search the organization's repositories that aren't cloned
memory = "~/agents/ada"     # optional: the agent's trama memory repository, read as a source
```

A workspace never sees another: `init` cross-references only the repositories of the checkout's own workspace.

## The SessionStart hook

The plugin adds a hook that, in every session, tells Claude where the repository's docs and presets are, where the workspace map is, and which units the docs are behind on. It only reads, prints nothing outside a repository with docs, and never updates them: that is `/dtb:sync`, when you decide it is worth it. It needs `python3` (3.9 or later).

## References

The style presets (`presets/codestyle/`) build on:

- *Refactoring*, Martin Fowler.
- *Working Effectively with Legacy Code*, Michael Feathers.
- *Clean Code*, Robert C. Martin.
- *Clean Architecture*, Robert C. Martin.
- [Ultimate Go](https://github.com/ardanlabs/gotraining/tree/master/topics/go), Ardan Labs.
