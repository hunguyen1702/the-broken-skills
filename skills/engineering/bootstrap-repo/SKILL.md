---
name: bootstrap-repo
description: Plan and set up the dev foundation of a greenfield code repo through an interview, sourced research, and a user-approved plan. Use when a code repo holds no dev setup at all, whether exploration (such as during shape) reveals it or the user asks to bootstrap a new project. Not for a repo with partial setup (extend that instead), and not for choosing application libraries such as auth, database, or UI — a spec settles those.
---

# Bootstrap Repo

Give a greenfield repo its dev foundation before any feature work, so later sessions build on settled tooling instead of improvising it piece by piece.

## 1. Confirm the repo is greenfield

The repo qualifies when it is a code project, or about to become one, with none of the foundation in `references/checklist.md`: no version pin, no lint or format config, no test runner, no CI, no agent instructions. When any piece already exists, stop and tell the user which pieces you found — extending a partial setup is ordinary work, not this skill.

## 2. Settle the decisions

Load the "grilling" skill unless its rules are already in your context, and settle:

- Language.
- Kind of program: CLI, web API, web app, library, mobile app, or other.
- Main framework, only when the user is already certain. An open framework choice stays open for the spec; do not force it here.
- CI provider.

When an earlier framing conversation already answered one, carry the answer instead of re-asking. Facts are yours to look up — whether the repo has a remote, whether mise is installed, what the latest stable language version is — never questions for the user. Done when each decision is settled or deliberately left open.

## 3. Research the foundation

For every area in `references/checklist.md`, find the current standard setup for the chosen language and kind of program. Dispatch fresh-context subagents in parallel, one per area; without subagent support, research each area inline. Trust sources in this order: official standards and docs, then established best practice, then successful projects in that ecosystem. Done when every area has a recommendation with its source, or a stated reason to skip it.

When the project layout research finds the framework sets the layout only partly or not at all, ask the user whether to run a layout phase, in one question that says what the framework already fixes and what the phase would add. On yes, read `references/project-layout.md` and design the layout from it.

## 4. Plan and get approval

Write one plan: every file to create, every tool to install with its version, the layout when the user chose the layout phase, and the source behind each choice. Wait for the user's approval, then execute the plan exactly. When reality blocks a step — a tool fails to install, a version does not exist — stop and ask; never substitute on your own.

## 5. Write the agent instructions

Load the "write-agent-instructions" skill and follow it. Cover the content the agent-instructions section of `references/checklist.md` requires, so a fresh session can work without rediscovering the setup. When the layout phase ran, also write the layout file from the template in `references/project-layout.md`.

## 6. Verify

Run the linter, the formatter, the test runner against one sample test, and the secret scanner; fix the setup until all four pass. Run `git init` when the repo has no history yet. Ask the user whether to commit; never commit unasked.
