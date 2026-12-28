# The main workflow

The skills you call yourself in the workflow the [README](../README.md#the-main-workflow) describes, grouped by stage. The rest are [behind the curtain](behind-the-curtain.md).

## Setup

| Skill | What it does | Use when | Source |
| --- | --- | --- | --- |
| [`setup-the-broken-skills`](../skills/engineering/setup-the-broken-skills/SKILL.md) | Records the repo's issue tracker, labels, and domain doc rules in `.the-broken-skills/`, committed or kept out of git. | Once per repo, before the first plan. Needs `python3`. | Adapted from mattpocock/skills `setup-matt-pocock-skills` (MIT) |
| [`minimap`](../skills/productivity/minimap/SKILL.md) | Builds a home repo that maps your other repos and loads each one's rules, skills, plugins, and MCP servers on demand; hooks hand every agent and subagent a repo's rules before its first touch. | You work across several repos and want one place to start sessions from. Needs `python3`. | Inspired by [The Home Repo Pattern](https://www.aihero.dev/the-home-repo-pattern) |

## Plan

| Skill | What it does | Use when | Source |
| --- | --- | --- | --- |
| [`shape`](../skills/engineering/shape/SKILL.md) | Frames a request through an interview, then plans it as one spec or as a roadmap of phases. | You start any planned work, or resume a plan from its phase or checkpoint ticket. | Ideas from mattpocock/skills `grill-with-docs` and `wayfinder` |
| [`checkpoint`](../skills/engineering/checkpoint/SKILL.md) | Saves the planning session into one checkpoint issue that `shape` resumes from. | The plan must move to another person or machine. | |
| [`scout`](../skills/engineering/scout/SKILL.md) | Researches a question against primary sources in a background agent and saves the cited findings in the repo. | A plan needs facts from docs or APIs before a decision. | Copied from mattpocock/skills `research` (MIT) |
| [`probe`](../skills/engineering/probe/SKILL.md) | Builds a throwaway prototype in its own worktree to test a design idea, a UI, or a third-party API. | A design looks right but you need to build it to be sure. | Adapted from mattpocock/skills `prototype` (MIT) |
| [`to-spec`](../skills/engineering/to-spec/SKILL.md) | Turns the current conversation into a spec and publishes it as an issue, without a new interview. | A discussion outside `shape` settled enough to write down; `shape` runs it for you. | Adapted from mattpocock/skills (MIT) |
| [`to-tickets`](../skills/engineering/to-tickets/SKILL.md) | Breaks a spec into tracer-bullet tickets with blocking edges and publishes them. | A spec is published and ready to build. | Adapted from mattpocock/skills (MIT) |

## Build

| Skill | What it does | Use when | Source |
| --- | --- | --- | --- |
| [`implement`](../skills/engineering/implement/SKILL.md) | Builds one ticket test-first and commits, without review or PR. | You want to drive the review of each ticket yourself. | Adapted from mattpocock/skills (MIT) |
| [`implement-spec`](../skills/engineering/implement-spec/SKILL.md) | Builds every ticket of a spec in parallel worktrees and merges them into one integration branch, without review or PR, cleaning up each ticket's worktree after it merges. | You want a whole spec built and will review the result yourself. | Adapted from mattpocock/skills (MIT) |
| [`auto-implement`](../skills/engineering/auto-implement/SKILL.md) | Builds one ticket, loops review and fixes until clean, and opens a PR that closes the ticket. | You trust the agent with one ticket end to end. | "Never block on the human" from pstack (MIT) |
| [`auto-implement-spec`](../skills/engineering/auto-implement-spec/SKILL.md) | Builds a whole spec, runs the review loop over it (or per ticket with `--strict`), and opens one PR, then cleans up once the PR merges. | You trust the agent with a whole spec end to end. | "Never block on the human" from pstack (MIT) |
| [`quick-change`](../skills/engineering/quick-change/SKILL.md) | Builds a small change from chat on a new branch, runs the review loop, and opens a PR. | The change is too small for a spec or ticket. | |

## Review

| Skill | What it does | Use when | Source |
| --- | --- | --- | --- |
| [`code-review`](../skills/engineering/code-review/SKILL.md) | Reviews the changes since a commit, branch, or PR on standards, spec, correctness, and security, one subagent per axis. | You built in manual mode, or want a second look at any diff. | From mattpocock/skills, ponytail, caveman, and Anthropic's claude-code-security-review |
| [`handle-code-review-findings`](../skills/engineering/handle-code-review-findings/SKILL.md) | Judges each `code-review` finding, fixes the ones worth fixing, and files follow-up issues for the rest. | A `code-review` report is in front of you. | |
| [`review-pr`](../skills/engineering/review-pr/SKILL.md) | Reviews a GitHub PR with `code-review` and posts the findings as inline comments, after your approval or right away with `--mode auto`. | You review someone else's PR. | Idea from developer-kit |

## Improve

| Skill | What it does | Use when | Source |
| --- | --- | --- | --- |
| [`retro`](../skills/engineering/retro/SKILL.md) | Reads unread session logs, finds where the agent waited on you or got things wrong, and opens one ticket of fixes. | From time to time, after a batch of sessions. | Adapted from mattpocock/skills `retro` (MIT) |
