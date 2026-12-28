---
name: auto-implement-spec
description: "Implement every ticket of a spec, review and fix each ticket in its own loop before it merges, and open one PR ready for review."
argument-hint: "<spec> [--strict] [--max-rounds N]"
disable-model-invocation: true
---

# Auto Implement Spec

Build a whole spec as many auto-implement runs at once, get its work through a review loop, and pull the user in only when a finding needs them.

Follow every section of [SPEC-IMPLEMENTATION.md](../implement-spec/SPEC-IMPLEMENTATION.md), with the review of the mode below.

## Never block on the human

Work by [NEVER-BLOCK-ON-THE-HUMAN.md](../auto-implement/NEVER-BLOCK-ON-THE-HUMAN.md) for the whole run.

## Choose the mode

Run in **strict mode** when the user passes `--strict` or asks in words for each ticket to be reviewed before it merges. Otherwise run in **default mode**. `--max-rounds` applies to each review loop the mode runs.

## Handle the findings

Have each round's findings handled by a fresh fixer subagent with a fresh context window in the worktree under review, briefed with the review report, the ticket or tickets under review, and the spec. Have it return escalated findings to you instead of asking the user, since a subagent cannot reach them. When you cannot start subagents, handle the findings in this session.

## Default mode: review the whole spec once

Build and merge every ticket without review. Then follow [REVIEW-LOOP.md](../auto-implement/REVIEW-LOOP.md) on the worktree holding the integration branch, with the commit the integration branch started from as the fixed point, so the review sees the whole spec's work. Wherever it asks for the ticket, pass every ticket of the spec.

## Strict mode: review each ticket before it merges

When an implementer reports its ticket done, follow [REVIEW-LOOP.md](../auto-implement/REVIEW-LOOP.md) on that ticket's worktree, with the integration branch as the fixed point: the implementer merged its tip in, so the diff holds this ticket's work only.

A ticket whose loop did not end blocked goes to the merger. When it merges with findings still open, keep its worktree for the user instead of cleaning it up. Tickets review independently, so one ticket's loop never holds up another's.

When a ticket's loop ends blocked, pause that ticket and every ticket it blocks, and tell the user at once: the ticket, why its loop stopped, and the questions to answer. Keep building and reviewing the tickets that do not depend on it. Once the user answers, carry the ticket on from where it paused.

## Finish

When every ticket is merged and no review loop ended blocked, push the integration branch and open a PR ready for review against the default branch, with a body written by the "pr" skill. Link the spec so that merging the PR closes it, and list the tickets without a closing keyword, since each closed when it merged.

Otherwise open no PR. Report the paused tickets, or the escalated findings of the default-mode loop, with the questions to answer.

Either way, report the tickets merged, the follow-up issues created, the open findings of every loop, and the rejected and nit findings left unfixed.

## After the PR

When you opened a PR, wait for it to close, checking its state every few minutes without a time limit. When it merges, load the "cleanup" skill for the integration branch. When it closes unmerged, clean up nothing and tell the user.
