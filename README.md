# claude-skills

The `dtb` Claude Code plugin: the skills I use to code, in any project.

- `dtb:git`: Git conventions (Conventional Commits, a branch and a PR per session, immutable tags).
- `dtb:init`: builds a repository's `.dtb/` folder (glossary, domain, architecture and code style, on top of the presets in `presets/codestyle/`).
- `dtb:sync`: keeps `.dtb/` current from what came in since it was last written (merged PRs, fixes, review comments, preset changes), writing only the changes you approve.
- `dtb:code-refactoring`: refactoring without changing behavior, tests first and in small steps, toward `.dtb/CODESTYLE.md`; needs `/dtb:init` first.
- `dtb:code-review`: reviews a PR, a branch or the local diff against `.dtb/`, alone or with reviewers on other models, and posts only after your ok.
- `dtb:code-review-reply`: works through the review a PR received, checks each comment in the code, fixes what holds on the PR's branch and replies to every thread, after your ok.

## Install

```
/plugin marketplace add dbalduini/claude-skills
/plugin install dtb@dtb
```

For cloud sessions and scheduled tasks, add the plugin to your account at claude.ai/customize/plugins.

## References

The style presets (`presets/codestyle/`) build on:

- *Refactoring*, Martin Fowler.
- *Working Effectively with Legacy Code*, Michael Feathers.
- *Clean Code*, Robert C. Martin.
- *Clean Architecture*, Robert C. Martin.
- [Ultimate Go](https://github.com/ardanlabs/gotraining/tree/master/topics/go), Ardan Labs.
