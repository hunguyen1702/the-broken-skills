# Behind the curtain

The skills outside [the main workflow](the-main-workflow.md): the ones other skills or the agent load on their own, and the side tools you call now and then. Grouped by category.

## Agent

| Skill | What it does | When it runs | Source |
| --- | --- | --- | --- |
| [`skill-cook`](../skills/agent/skill-cook/SKILL.md) | Creates a new skill for Claude Code, Codex, Pi, or any mix, from scaffold to validation. | You call it to add a skill. | |
| [`skill-copycat`](../skills/agent/skill-copycat/SKILL.md) | Extracts the distinctive techniques from skills or articles into one digest for the session. | You call it to learn from someone else's skills. | |
| [`skill-taste`](../skills/agent/skill-taste/SKILL.md) | Edits and evaluates an existing skill, with output and trigger evals. | You call it to improve a skill. | |
| [`skill-writing`](../skills/agent/skill-writing/SKILL.md) | Rules for writing a skill's description, body, and references so it runs the same on all three agents. | Loaded by `skill-cook` and `skill-taste`, or when the agent edits a skill. | |
| [`write-agent-instructions`](../skills/agent/write-agent-instructions/SKILL.md) | Writes or revamps `AGENTS.md` and `CLAUDE.md`, keeping only rules the agent cannot discover. | Loads when the agent creates or adds a rule to these files. | |

## Engineering

| Skill | What it does | When it runs | Source |
| --- | --- | --- | --- |
| [`bootstrap-repo`](../skills/engineering/bootstrap-repo/SKILL.md) | Sets up the dev foundation of a greenfield repo: language version, lint, tests, CI, hooks, agent instructions, and an optional project layout. | Loaded by `shape` when the repo has no setup, or you call it on a new project. | |
| [`codebase-design`](../skills/engineering/codebase-design/SKILL.md) | Shared vocabulary for designing deep modules: interface, seam, adapter, depth, leverage. | Loads when a module's interface is designed or changed. | Copied from mattpocock/skills (MIT) |
| [`commit-changes`](../skills/engineering/commit-changes/SKILL.md) | Groups changes into ordered commits with Conventional Commits messages. | Loads when the agent is about to commit. | |
| [`consolidate-knowledge`](../skills/engineering/consolidate-knowledge/SKILL.md) | Audits agent instructions and docs for conflicts, stale points, and duplicates, and files one issue. | You call it when the docs feel bloated. | |
| [`design-contracts`](../skills/engineering/design-contracts/SKILL.md) | Vocabulary for settling what a module guarantees, how it fails, and which decisions to settle now. | Loaded by `spec-design` and `review-spec`. | |
| [`diagnosing-bugs`](../skills/engineering/diagnosing-bugs/SKILL.md) | Diagnoses a hard bug or regression: builds a tight red/green loop first, then minimises, ranks hypotheses, instruments, fixes with a regression test, and cleans up. | Loads when you say "diagnose" or "debug this", or report something broken, failing, or slow. | Copied from mattpocock/skills (MIT) |
| [`domain-modeling`](../skills/engineering/domain-modeling/SKILL.md) | Sharpens the domain model: challenges terms against `GLOSSARY.md` and records hard-to-reverse decisions as ADRs. | Loaded by `shape`, or when terms or ADRs come up. | Copied from mattpocock/skills (MIT) |
| [`grilling`](../skills/engineering/grilling/SKILL.md) | Interviews you in rounds of numbered questions with recommended answers until you share one understanding. | Loaded by `shape`, or you call it to stress-test an idea. | Adapted from mattpocock/skills (MIT) |
| [`handle-pr-comments`](../skills/engineering/handle-pr-comments/SKILL.md) | Judges the review comments on your PR, fixes the valid ones after your approval, and replies to and resolves each thread. | Loads when you ask to address comments on your PR. | |
| [`lean-change`](../skills/engineering/lean-change/SKILL.md) | Changes code with the smallest blast radius: reuse first, no speculative abstractions. | Loads when the agent implements, fixes, or refactors code. | Adapted from ponytail (MIT) |
| [`pr`](../skills/engineering/pr/SKILL.md) | Writes a PR body that is fast to review. | Loads when the agent writes a PR body. | Copied from mattpocock/skills (MIT) |
| [`pr-review-comments`](../skills/engineering/pr-review-comments/SKILL.md) | Posts a JSON list of review findings as inline comments on a GitHub PR. | Loaded by `review-pr`. | Copied from developer-kit (MIT) |
| [`review-spec`](../skills/engineering/review-spec/SKILL.md) | Checks a fresh spec against the session that planned it and fixes what it misses. | Loaded by `spec-design` after the spec is published. | |
| [`roadmap-breakdown`](../skills/engineering/roadmap-breakdown/SKILL.md) | Splits a request too large for one spec into phases and publishes them as phase tickets. | Loaded by `shape` for large work. | |
| [`spec-design`](../skills/engineering/spec-design/SKILL.md) | Settles the solution for a request or phase, then publishes it through `to-spec` and `review-spec`. | Loaded by `shape` for work that fits one spec. | |
| [`tdd`](../skills/engineering/tdd/SKILL.md) | Test-driven development in red-green slices, testing only at agreed seams. | Loaded by the build skills, or when you ask for test-first work. | Adapted from mattpocock/skills and pstack (MIT) |
| [`test-writing-principles`](../skills/engineering/test-writing-principles/SKILL.md) | Principles for good tests and for choosing a real dependency or a test double. | Loads when the agent writes or changes tests. | Adapted from mattpocock/skills (MIT) |
| [`vet`](../skills/engineering/vet/SKILL.md) | Checks a point from the conversation against standards, best practice, and successful projects, each claim cited. | You call it to verify a claim before you rely on it. | |
| [`worktree`](../skills/engineering/worktree/SKILL.md) | Finds or creates the worktree for a branch with one script, carrying over env files, dependencies, and the `.the-broken-skills/` config, and reuses it for follow-up work on the same scope. | Loaded by `implement-spec` and `probe`, or when the agent or you need a worktree. | |
| [`cleanup`](../skills/engineering/cleanup/SKILL.md) | Cleans up after a merged branch: stops the containers its task started, removes its worktree, deletes the local branch, and closes the tickets still open, keeping volumes and the build cache. Without a branch, sweeps every merged worktree. | Loaded by `implement-spec` after each ticket merges and by `auto-implement-spec` after its PR merges, or when you ask to clean up merged worktrees. | |
| [`writing-doc-principles`](../skills/engineering/writing-doc-principles/SKILL.md) | Principles for repo docs that are not code: record only what code and git history don't show, and update the doc on a topic instead of adding one. Repo instructions and the skill that owns a file override it. | Loads when the agent creates or edits a doc, or from `lean-change`. | |

## Productivity

| Skill | What it does | When it runs | Source |
| --- | --- | --- | --- |
| [`be-short`](../skills/productivity/be-short/SKILL.md) | Answers only the question asked, short and on point. | You call it for a quick answer. | |
| [`better-talk`](../skills/productivity/better-talk/SKILL.md) | Chat replies that answer first, judge claims on the facts, and ask questions you can answer at once. | Always on: hooks load it at session start. | |
| [`council`](../skills/productivity/council/SKILL.md) | Puts a decision to several models through an OpenAI-compatible gateway; they answer alone, rank each other anonymously, and a chairman model concludes. | You call it for a decision worth several opinions. Needs `python3` and a gateway such as 9router or OpenRouter. | Flow from karpathy/llm-council |
| [`dig-in`](../skills/productivity/dig-in/SKILL.md) | Digs into a topic at your goal and level, with a fresh researcher per part. | You call it to learn a topic in depth. | |
| [`handoff`](../skills/productivity/handoff/SKILL.md) | Compacts the conversation into a handoff document for the next session. | You call it before you start a new session. | Adapted from mattpocock/skills (MIT) |
| [`huh`](../skills/productivity/huh/SKILL.md) | Explains again, in simple words, something you did not understand. | You call it when a reply lost you. | |
| [`in-your-own-words`](../skills/productivity/in-your-own-words/SKILL.md) | Restates in its own words what it thinks your goals are and what problem you are trying to solve. | You call it to check that the agent understood you. | Copied from pstack (MIT) |
| [`journal`](../skills/productivity/journal/SKILL.md) | Logs decisions, corrections, and open questions turn by turn so a new session can pick the work up. | Loaded by `shape`, or you call it; `off` stops it. Needs `python3`. | |
| [`loop`](../skills/productivity/loop/SKILL.md) | Repeats a piece of work in rounds until a checkable outcome holds or a limit is reached. | Loads when you or a skill ask to loop until an outcome is met. | |
| [`name-session`](../skills/productivity/name-session/SKILL.md) | Names the current session with local Ollama. | You call it to name a session. | |
| [`namer-service`](../skills/productivity/namer-service/SKILL.md) | Checks and starts the Ollama service that `name-session` uses. | You call it when naming fails. | |
| [`optimize-my-usage`](../skills/productivity/optimize-my-usage/SKILL.md) | Sets up staggered usage-window triggers and isolated Claude Code and Codex profiles. | You call it to spread subscription usage across the day. Needs Python 3.10+. | |
| [`refine-prompt`](../skills/productivity/refine-prompt/SKILL.md) | Rewrites your rough prompt into a clear, precise one without adding to it, asks for approval, then carries it out. | You call it with the prompt to refine. | |
| [`tldr`](../skills/productivity/tldr/SKILL.md) | Summarizes an article in its own structure, keeping the argument chain and why behind each claim. | You call it on a URL, pasted text, or file. | |
| [`to-todo`](../skills/productivity/to-todo/SKILL.md) | Records work for later as tickets labelled `todo`. | You call it to park an idea. | |

## Tooling

| Skill | What it does | When it runs | Source |
| --- | --- | --- | --- |
| [`gkg`](../skills/tooling/gkg/SKILL.md) | Searches definitions, finds references, and maps a repo with the GitLab Knowledge Graph. | Loads when you search a codebase through gkg. | |
| [`skills-npx`](../skills/tooling/skills-npx/SKILL.md) | Installs or removes third-party skills with `npx skills@latest`. | You call it to manage outside skills. | |
