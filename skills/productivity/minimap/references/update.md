# Update a home repo

Run every command from the home repo root with `python3 .minimap/bin/minimap.py`. First copy `<minimap>/scripts/minimap.py` over `.minimap/bin/minimap.py`, so the home repo runs the current script, and mention it in the report when the file changed. Then run `hooks`, so the agent hooks match the script; when it rewrote `.codex/hooks.json`, tell the user to trust the hooks again in Codex's `/hooks`. When rule 2 of `AGENTS.md` lacks the hook sentence of `references/templates.md`, propose adding it.

Read `AGENTS.md` and only the area files the job touches. Change only the parts the job needs, and show the draft of each change before writing it.

## Add repos

Follow steps 1 to 4 of `references/create.md` for the new repos only: name them, survey them, and draft where they go. While surveying, also check the existing repos' wiring towards the new ones, but only in the areas the new repos join. Then run `set <name> <path>` for each, write the approved changes, and switch to the tiered layout when the home repo passes 6 repos or one area.

## Remove repos

Find every `{{name}}` of the repo in tracked files and show the user what you would change: its block, its edges in other blocks, knowledge entries that name it. After approval, run `remove <name>` and apply the changes. A knowledge entry that only covered that repo goes too, once the user agrees.

## Rescan wiring

Ask which areas to rescan (recommend the ones the user named, or all of them when they named none). Survey their repos per `references/survey.md`, then show the difference against the current map: new edges, edges whose evidence is gone, changed descriptions. Write only what the user approves.

## Relink child skills, plugins, and MCP servers

Agents load skills, plugins, and MCP servers only from their working directory, so the home repo carries copies of each child repo's:

- Skills become symlinks in `.claude/skills/` and `.agents/skills/`, named `<repo>--<skill>`.
- Plugins and MCP servers become entries in the same kind of config file in the home repo, with relative paths made absolute. Claude plugins go to `.claude/settings.local.json`.

None of it reaches git: links and config files are listed in `.git/info/exclude`, and the pre-commit hook blocks a config file that holds linked entries. `load` links one repo; `link` links every repo, and with names, only theirs. Run `link` when the home repo was cloned fresh, when child repos changed their skills, plugins, or MCP servers, or when the update copied a newer script. It needs no draft: it changes only links and entries it added, and the home repo's own entry wins every name clash.

Report each `linked`, `added`, `updated`, `unlinked`, `removed`, and `skipped` line. Act on the `skipped` ones:

- A file or folder minimap did not create, or a name the home repo already uses: leave it and tell the user.
- A config file tracked by git: tell the user that linked entries can carry local paths and secrets, so that file is skipped until they run the `git rm --cached` command the line shows. On every other clone, the next pull deletes the file from disk and `link` writes it again.
- A plugin whose marketplace is unknown, or Codex config on python older than 3.11: pass the reason on.

New plugins and MCP servers take effect in a new agent session. When `link` created a skill folder, tell the user to restart open agent sessions once, so they watch the new folder.

## Add or edit knowledge

1. Collect the content from the user, or from files they point at. Ask until you know which repos it covers and where it came from.
2. When it is about a single repo, say it belongs in that repo and ask whether to keep it here anyway.
3. Draft the entry in the knowledge format of `references/templates.md`, with `Updated` set to today. For an edit, change only what the user asked and keep the rest.
4. Add one index line in the area file of the area it covers, or in `## Knowledge` of `AGENTS.md` when it spans areas. In the flat layout, the line always goes in `AGENTS.md`.

Done when the entry and its index line exist and the user approved both.

## Finish

Run `check-paths --all` and fix every hit. Commit only when the user asks. Report each change, each warning and the user's choice, and anything skipped with the reason.
