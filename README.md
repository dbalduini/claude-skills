# claude-skills

The `dtb` plugin for Claude Code, Codex and OpenCode: the skills I use to code, in any project.

- `dtb:git`: Git conventions (Conventional Commits, a branch and a PR per session, immutable tags).
- `dtb:init`: builds a repository's `.dtb/` folder (glossary, domain, architecture and code style, on top of the presets in `presets/codestyle/`).
- `dtb:sync`: keeps `.dtb/` current from what came in since it was last written (merged PRs, fixes, review comments, preset changes), writing only the changes you approve.
- `dtb:code-refactoring`: refactoring without changing behavior, tests first and in small steps, toward `.dtb/CODESTYLE.md`; needs `/dtb:init` first.
- `dtb:code-review`: reviews a PR, a branch or the local diff against `.dtb/`, alone or with reviewers on other models, and posts only after your ok.
- `dtb:code-review-reply`: works through the review a PR received, checks each comment in the code, fixes what holds on the PR's branch and replies to every thread, after your ok.
- `dtb:clean`: cleans the checkout after the work is merged: local branches whose PR was merged, their worktrees, stale remote refs and tool caches; asks before anything that might hold work.

## Install

### Codex Cloud

When working on this repository, Codex discovers the seven skills through
`.agents/skills`, a relative link to the tracked `skills/` directory.

For **another project**, run this once from the target checkout (Python 3.9+).
A teammate or a cloud setup with GitHub access can do this too.

```sh
src=$(mktemp -d)
git clone --depth 1 https://github.com/dbalduini/claude-skills.git "$src/dtb"
python3 "$src/dtb/scripts/export-codex.py" "$PWD"
git add .agents/skills/dtb
```

Review and commit the staged snapshot on the branch used by your cloud task.
Open a new [Codex Cloud task](https://learn.chatgpt.com/docs/environments/cloud-environments)
with that project and ask: `Use $dtb:code-review --no-post to review the local diff.`
The snapshot includes the presets, shared instructions and scripts. It needs
no local marketplace, setup download or running laptop. To upgrade, move the
old snapshot aside, repeat the export and review the diff. The exporter reads
the source checkout's HEAD, records it in REVISION and refuses to overwrite files.

Use Python 3.12+ for the review helpers. PR operations need authenticated GitHub
access. Optional external reviewers also need network access and their own
credentials. Keep credentials out of the snapshot.

### Codex CLI

For personal use across local projects:

```sh
codex plugin marketplace add dbalduini/claude-skills
codex plugin add dtb@dtb
```

Choose one installation per project to avoid duplicate entries. A personal
installation does not sync to Cloud.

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

## References

The style presets (`presets/codestyle/`) build on:

- *Refactoring*, Martin Fowler.
- *Working Effectively with Legacy Code*, Michael Feathers.
- *Clean Code*, Robert C. Martin.
- *Clean Architecture*, Robert C. Martin.
- [Ultimate Go](https://github.com/ardanlabs/gotraining/tree/master/topics/go), Ardan Labs.
