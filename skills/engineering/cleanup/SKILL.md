---
name: cleanup
description: "Clean up after a merged branch: stop the containers its task started, remove its worktree, delete the local branch, and close the tickets its work completed. Use when a branch has just merged and a skill such as implement-spec hands off, or when the user asks to clean up merged worktrees or branch environments. Not for branches that are not merged yet."
---

# Cleanup

## 1. Pick the branches

Clean the branch you were given. Without one, sweep every worktree of the repo whose branch is merged.

A branch is merged when its work is in its target: the integration branch for a ticket branch, the default branch otherwise. Check a branch with a PR by the PR's state, since squash and rebase merges leave its commits outside the target, where git ancestry misses them. Never touch the main checkout or the default branch.

Done when every branch to clean is listed with its worktree.

## 2. Clean each branch

Work in this order, because the worktree's path is how you tell which containers belong to the branch:

1. **Environment**: stop and remove the containers and Compose projects started for the branch's task from inside its worktree. Leave the ones the user started to run things on, and any project another checkout shares, such as one whose name comes from a compose `name:` or `COMPOSE_PROJECT_NAME`; when you cannot tell, leave it and report it. Keep volumes, built images, and the build cache, so the next build stays fast.
2. **Worktree**: remove it. When it holds uncommitted or untracked changes, skip the branch and report it; never force the removal.
3. **Branch**: delete the local branch with `git branch -d`, and keep the remote one. When `-d` refuses a branch merged by squash or rebase, force the delete only if its tip matches the merged PR's head, so no unmerged commit is lost.
4. **Tickets**: close the ticket whose work the branch completed, and the spec when the branch is its integration branch, with a comment naming the merge. Skip any already closed. A closing keyword closes an issue only when its PR merges into the default branch, so tickets of stacked or integration-branch PRs stay open. Branch names carry no ticket number, so find the ticket through the skill that handed off or the PR's links; when you find none, report the branch as having no ticket.

Done when every listed branch is cleaned or reported with the reason it was skipped.
