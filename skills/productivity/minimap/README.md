# minimap

Build and maintain a **home repo**: one git repo you start every agent session in, which maps the other repos you work on. Agents read the map top-down, like the minimap of a strategy game, and open an area's detail only when the task reaches it.

Inspired by [The Home Repo Pattern](https://www.aihero.dev/the-home-repo-pattern) by Matt Pocock.

## Use

```text
/minimap                      # create a home repo here, or ask what to update
/minimap create               # survey repos, review the map, then init
/minimap update add billing   # add, remove, rescan, or add knowledge
```

On Codex, call it as `$minimap`; on Pi, as `/skill:minimap`.

## What it builds

```text
<home>/
├── AGENTS.md              # rules + top-level map, always loaded
├── CLAUDE.md              # @AGENTS.md
├── repos.example          # tracked: name -> git remote
├── repos.local            # gitignored: name -> path on this machine
├── .claude/settings.json, .codex/hooks.json, .pi/extensions/minimap.ts  # agent hooks
├── maps/<area>.md         # per-area repo blocks (tiered layout only)
├── docs/knowledge/        # cross-repo context no single repo records
└── .minimap/bin/minimap.py
```

- Docs name repos as `{{name}}` placeholders, never by path. A pre-commit hook (`minimap.py check-paths`) blocks commits that contain local paths.
- Before touching a repo, the agent runs `minimap.py load <name>`. It prints the repo's own instruction files between `=== {{name}} instructions ===` delimiters, so repo rules (a company's, for example) apply in their scope. Rules in the home `AGENTS.md` win on conflict, with a `Warning:` line.
- Agents forget that rule, and subagents never see it, so `install` (and `minimap.py hooks`) adds tracked hooks for Claude Code (`.claude/settings.json`), Codex (`.codex/hooks.json`), and Pi (`.pi/extensions/minimap.ts`). The first tool call an agent or subagent makes into a child repo is blocked, with that repo's `load` output as the reason; the retry goes through. Compaction resets it. Codex runs the hooks once you trust them in `/hooks`; subagent coverage on Codex and Pi is best-effort, and a Bash command that builds a path at run time can slip past.
- `load` also links the repo's skills, plugins, and MCP servers into the home repo, so the agent can use them from there. Skills (`.claude/skills/*`, `.agents/skills/*`) become symlinks named `<repo>--<skill>`. Plugins and MCP servers are copied into the same kind of config file in the home repo, for Claude Code (`.mcp.json`, plugins in `.claude/settings.local.json`), Codex (`.codex/config.toml`, needs Python 3.11+), and Pi (`.pi/mcp.json`, `.pi/settings.json`), with relative paths made absolute. The home repo's own entries win name clashes. `minimap.py link` rebuilds or updates all of it for every repo, for example after a fresh clone or when a child repo changes; `link-skills` still works as an alias.
- Linked files never reach git: they are listed in `.git/info/exclude`, a config file git already tracks is skipped until you `git rm --cached` it, and the pre-commit hook blocks a staged config file that holds linked entries, since those can carry secrets.
- `.minimap/allow-paths` lists globs of files the path check skips, such as runbooks that mention `~/` folders.
- The skill only reads child repos; it never writes to them. To survey the latest code, it fetches each child repo, stashes its changes, checks out the remote default branch, and puts the repo back as it was when the survey ends.
- On a new machine, `python3 .minimap/bin/minimap.py init-paths` fills `repos.local`, `--root <dir> --clone` clones the missing repos, and `link` links their skills, plugins, and MCP servers.

Needs `python3` and `git`.
