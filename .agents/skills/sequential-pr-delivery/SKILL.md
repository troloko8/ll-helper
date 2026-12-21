---
name: sequential-pr-delivery
description: Plan, deliver, or resume a batch of LLHelper tasks supplied by the user or selected from the current sprint. Obtain approval of the final plan, then deliver each task through its own PR and post-merge CI.
---

## Prepare the batch

Record the start time at invocation. Ask together for missing task inputs: the user's tasks, or the selection criteria and desired number of tasks from the current sprint. Default to 20 minutes for the entire batch when the user omits a time limit. Apply an explicit user limit or an explicit request to run without a deadline. When a limit applies, state the exact deadline and timezone. Count planning, approval, reviews and CI in the same budget unless the user sets another clock. Check the deadline before starting or resuming any work.

During planning, inspect the applicable project instructions, relevant heading of `docs/roadmap/current-sprint.md`, current target branch, existing implementation, tests and dependencies. For sprint selection, propose eligible open items with reasons for their order and surface blocked candidates. For a resumed batch, inspect existing changes, PRs and runs, and recover its approved plan and deadline.

## Choose a strategy

Before presenting the plan, choose a strategy automatically unless the user specified one. Respect available tools and permissions. Weigh complexity, dependencies and remaining time against the extra tokens and coordination required for delegation.

- **Single agent** for a small task.
- **Sequential** for tightly coupled tasks or when parallel analysis offers little benefit. The main agent handles the whole sequence.
- **Hybrid** for substantial independent investigations. Group related tasks by area and choose the smallest useful number of parallel subagents within available capacity.
- **Hybrid with independent final review** for broad refactors or risks spanning multiple PRs. Parallelize only independent investigations. Keep dependent work sequential even when a final review is warranted.

## Present the plan for approval

Show the target branch, ordered tasks, deadline and batch-wide stop conditions in chat. Under **Стратегия выполнения**, name the strategy and explain why it fits. State worktree use, how many subagents will handle which tasks and when, whether a final review is planned and what fallback is allowed if delegation fails.

For each task give a short specification:

- **Goal and scope** — observable end result, affected areas, constraints and exclusions.
- **Acceptance** — concrete examples of what must pass, including a relevant failure or boundary case.
- **Implementation and evidence** — likely changes and dependencies; for each criterion, the test or manual observation, expected result and evidence to report.
- **Permissions** — list common authorized actions once, including deletion of each merged task branch locally and on its PR remote, and removal of a linked worktree created exclusively for that item. Identify any extra action by task, including its target, purpose and effect. User authorization and tool access are separate.

Resolve factual questions from the repository. Group remaining decisions that change the expected outcome, scope, acceptance evidence or necessary permissions under **🔴 Требуется решение**. Explain the alternatives and the consequence of each. Mark each outstanding grant **🔴 Требуется дополнительное разрешение**. If declined, propose a viable revised scope or leave the affected task blocked.

For every task and for the combined sequence, apply the hard-to-reverse effects gate from root `AGENTS.md`. Surface concrete effects as soon as discovered. After clarifications, include every applicable warning **before** requesting final approval, using the exact heading `## 🚨 Трудно или невозможно откатить`. Under it bold the task and triggering action, identify affected data, people or systems, explain why reverting code is insufficient and specify recovery or its absence. Group shared risks once and name the affected tasks. Reapply the root gate before the action that triggers the effect.

Present the consolidated **Финальный план** after material questions are resolved. End with **🔴 Требуется утверждение финального плана** and ask for an explicit decision on this version and any outstanding grants. Only start implementation after the user approves this plan, all critical ambiguities are resolved and required permissions are granted. An initial request to execute, a clarification, elapsed time or permission for a single action cannot substitute for final plan approval. For planning-only requests, hand back the plan. On resume, reuse recorded approval for the same plan, grants and deadline. If new evidence changes scope, risk, permissions or acceptance, pause, revise the plan and obtain approval of the change before continuing.

## Coordinate the approved work

Start subagents only after final approval and required grants. All subagents are limited to read-only analysis or review in the existing checkout. The main agent alone changes files, runs checks and delivers one PR at a time. Do not create worktrees for subagents.

Deliver any prerequisite items first, including post-merge CI. For each approved group of independent investigations, spawn the analysts in parallel against the same verified target revision. Give each its scope and constraints. Ask for concise findings with file references, risks and suggested checks. Wait for their reports, reconcile conflicts and recheck findings against the current code before implementing each affected item.

If delegation is unavailable or fails, report the gap. Continue alone only if the approved fallback covers it. Otherwise pause for a revised plan. Never count self-review as independent review.

## Deliver each item

1. Fetch the target branch. For a resumed batch, inspect existing work, PRs and post-merge runs first. Resume the earliest incomplete step. Preserve unrelated changes.
2. Start one branch from the verified target tip. If creating a linked worktree exclusively for this item, record its absolute path and branch in the task record. State the behavior and planned test. Implement only this item, run targeted checks, and update the documentation owners affected by the change.
3. Apply the repository's pre-commit-review skill, including its full local gate. After success, commit, push and open the PR against the target. Check required reviews and checks for the latest head SHA. If the head changes, verify the new revision.
4. On failure, read the failing job summary and logs. For test failures inspect available reports from the same run and attempt. Fix the cause, rerun checks, and preserve acceptance assertions and budgets.
5. Once branch protection is satisfied, merge through the normal PR workflow. Capture the actual merge SHA and wait for the separate push workflow on the target branch for that SHA. Only its successful conclusion completes the item, including the last item.
6. If post-merge CI fails, pause the batch, diagnose it, and deliver the correction through a protected PR under the same rules. Verify the corrective merge on the target before continuing.

7. After the target-branch push CI succeeds, clean up the branch created for this item under the approved plan, including for the last PR. Verify the merged PR's base, head repository, branch name and final head SHA. Delete only matching task refs. Treat an already absent ref as cleaned. Preserve a branch with newer commits, a protected branch, or one used by another worktree.
8. Before local branch deletion, check whether this item created a dedicated linked worktree. Match its recorded path, branch and PR head SHA against `git worktree list --porcelain`. Keep the main checkout and pre-existing or shared worktrees. Remove the recorded worktree only after confirming it is unlocked, has no staged, unstaged or untracked changes, and is no longer used by a person, chat, process or pending task. Inspect ignored files for local data that must be kept. If ownership, contents or usage are uncertain, retain the worktree and report the reason.
9. From a surviving checkout, run `git worktree remove <recorded-path>` without force and verify the path is gone from the worktree list. Keep the local branch if its worktree is retained or removal fails. For ordinary branch cleanup in a reused checkout, follow the branch checks below.
10. If the task branch is checked out here, check for staged, unstaged and untracked work. Preserve a dirty checkout and report cleanup pending. For a clean checkout, detach at the verified target merge commit before deleting the local branch with the safe merged-branch check. For the remote deletion use an explicit lease on the PR head SHA so a concurrent push is preserved. If a safety check refuses deletion, retain the ref and report why. Verify local and remote cleanup independently.

## Review the combined result

When the plan calls for independent final review, wait for the last item's post-merge CI to succeed. Spawn a fresh read-only subagent to assess the batch PRs together at the verified target merge SHA against the acceptance criteria. Ask it to check shared contracts and regressions across items.

The main agent verifies findings. Deliver confirmed, authorized fixes through a separate corrective PR under the same checks and post-merge CI, then verify the fixes against the findings. Pause for approval if a correction exceeds the agreed scope or permissions.

## Stop and report

Complete the batch once all items pass post-merge CI, any planned final review or approved fallback has finished, and required corrections are verified.

Stop at the shared deadline or a user-defined checkpoint, including during analysis or review. Pause when a product choice, an unauthorized side effect, or a required service still unavailable after diagnosis prevents progress. While a review or CI run is pending, monitor it within the remaining time. A timeout never authorizes a merge.

Summarize the strategy used, any fallback and review outcome. Report one line per item with outcome, local checks, PR, target-branch CI and separate branch/worktree cleanup results, plus total elapsed time. On interruption include current branch, SHA, uncommitted changes, pending run link if available, and one precise next action.
