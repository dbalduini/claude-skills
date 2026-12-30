# Tools

The agent's shell tools, for every repository. Use these; fall back to the standard tool only when one is missing, and say so.

| Task | Use | Not |
| --- | --- | --- |
| Search code | `rg` | `grep` |
| List files | `eza` | `ls` |
| Run commands | through `rtk` (condensed output) | raw output |
| Git | `git` | reading `.git/` |
| GitHub | `gh` | the browser |

Ask the tool that knows (see *For the AI that maintains it* in `presets/codestyle/principles.md`): history from `git log`/`git blame`, dependencies from the package manager, definitions from the type checker, before opening files.

## Instruments (macOS)

The profiler, driven from the shell by `xctrace` so the agent can record and read; the user opens the same `.trace` in Instruments.app.

- **Invoke** with `DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer xcrun xctrace` while `xcode-select` points to the Command Line Tools.
- **Record:** `xctrace record --template '<template>' --output run.trace --launch -- <command>`.
- **Read:** `xctrace export --input run.trace --toc`, then `--xpath` for the table you need; never read the whole export.
- **Templates:** CPU Profiler (where time goes), Allocations, Leaks, File Activity, Network.
- Best for native code and system questions (CPU, memory, I/O). For an interpreted language, the language preset's profiler names the functions.
