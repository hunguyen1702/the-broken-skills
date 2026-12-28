# Spec Implementation

How to build every ticket of a spec on one integration branch, shared by the "implement-spec" and "auto-implement-spec" skills. Adapted from mattpocock/skills `implement-spec` (MIT).

The issue tracker should have been provided to you. If not, tell the user to run the "setup-the-broken-skills" skill.

## Terms

**Task graph**: the spec's tickets with their blocking edges. The tickets are not a list of steps.

**Frontier**: every ticket not yet merged whose blockers are all merged into the integration branch.

**Integration branch**: the one branch that collects every ticket of the spec.

**Context pointer**: a reference to the spec, a ticket, a notes file, or a commit. Communication to and from subagents should be sparse: pass context pointers, not copies of what they point to.

## 1. Read the task graph

Read the spec and every ticket with its blocking edges. When the spec has no tickets, stop and tell the user to run the "to-tickets" skill first, because the breakdown needs their approval.

Done when you hold the full task graph and its first frontier.

## 2. Explore (optional)

When the tickets need exploration (codebase files, external docs), start one exploration subagent with a fresh context window. Have it save Markdown notes in a folder outside the repo that every later subagent can read, so implementers spend their context on building.

## 3. Create the integration branch

Create the integration branch from the default branch, and record the commit it starts from. Name it, each ticket branch, and each merge message as [PUBLIC-REFERENCES.md](../commit-changes/PUBLIC-REFERENCES.md) says: the integration branch by what the whole spec does.

## 4. Build the frontier

For each ticket on the frontier, start a fresh implementer subagent with a fresh context window, in its own worktree on its own branch based on the integration branch tip, created with the "worktree" skill. Run implementers in the background where you can, so independent tickets build at the same time. Brief each one with context pointers: the ticket, the spec, the notes folder, and the absolute path of [TICKET-IMPLEMENTATION.md](../implement/TICKET-IMPLEMENTATION.md), which it follows with the integration branch as its base. Before reporting done, it merges the integration branch tip into its own branch.

Done for a ticket when its implementer reports the ticket committed and its branch up to date with the integration branch.

## 5. Merge

Merge each finished ticket into the integration branch with a merger subagent, which resolves any conflict against the spec. When a merge changes the frontier, go back to step 4 for the new tickets.

After each merge, close the ticket with a comment naming the integration branch and the merge commit, so the ticket shows where its work landed. Leave the spec open. Then load the "cleanup" skill for the ticket's branch, unless the skill you follow keeps that ticket's worktree.

Done when every ticket is merged and closed, or every ticket left is waiting on one that cannot finish.

## 6. Report

Report the integration branch, the tickets merged, and any ticket that did not finish with the reason. Keep the worktrees of unfinished or kept tickets, and report their paths, since the user resumes from them.

## Without subagents

When you cannot start subagents, build the tickets one at a time in frontier order, each on its own branch from the integration branch tip, and merge it before starting the next.
