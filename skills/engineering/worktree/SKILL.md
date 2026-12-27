---
name: worktree
description: "Find or create a git worktree for a branch with one script, carrying over the repo's ignored files (env files, dependency folders, the .the-broken-skills config). Use whenever work needs its own worktree: a skill such as implement-spec or probe asks for one, the user asks for a worktree, or follow-up work continues a branch that may already have one. Not for listing or removing worktrees, or for a detached checkout such as the one review-pr makes."
---

# Worktree

`<script>` below means `python3 <skill>/scripts/worktree.py`, where `<skill>` is the folder containing this file. Run `<script> --help` for its flags. It prints the worktree's absolute path on stdout; do all further work through that path, and give it to any subagent as its working folder.

## One scope, one branch, one worktree

`-n <branch>` finds before it creates: when a worktree already holds the branch, the script returns it unchanged. So when work continues an existing scope, such as a fix or addition to a spec already built, a PR, or a ticket, pass that scope's branch (the integration branch, the PR's head branch, the ticket branch), and fetch first when the branch may exist only on the remote. Give a new branch name only to a new scope. `git worktree list` and the PR show which branch a scope lives on.

## First use in a repo

The repo's main checkout keeps the copy and symlink lists in `.the-broken-skills/worktree.json`. When that file is missing, propose the lists before creating the worktree:

- Find the ignored and untracked files a fresh checkout would lack and the work needs, judged by name only; never read env files or other secrets.
- Symlink what every worktree can share, such as dependency folders and caches. Copy what a worktree may change on its own, such as env files and local settings.

Ask the user to approve or edit the lists, then save them with `<script> --write-config -c <items> -s <items>`. Done when the file exists or the user declines one; when they decline, pass `-c` and `-s` on each run instead.

## From a home repo

A session started in a home repo works on a child repo through `-C <child path>`, with the path resolved as the home repo's `AGENTS.md` says. The script then reads the child's config and creates the worktree inside the child's folder.
