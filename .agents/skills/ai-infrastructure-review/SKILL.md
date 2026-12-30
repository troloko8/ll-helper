---
name: ai-infrastructure-review
description: Review LLHelper agent infrastructure changes across `AGENTS.md`, Codex guidance and skills, normative docs, and the context validator. Report semantic routing changes before applying them.
---

# AI Infrastructure Review

Maintain the repository's agent infrastructure without reviewing unrelated business logic. Use `.agents/skills/pre-commit-review/SKILL.md` for application-code commit readiness.

## Safety constraints

- Do not modify application code.
- Do not change `docs/roadmap/current-sprint.md`, `docs/roadmap/roadmap.md`, `docs/roadmap/backlog.md`, or `docs/roadmap/changelog.md`; report roadmap-owned findings separately.
- Do not commit, push, delete branches, or mutate remotes.
- Do not create new agent infrastructure unless the new-infrastructure gate below passes and the candidate is stated in the report.
- Keep each full normative instruction in one place. Link to it from consumers.
- Do not apply semantic routing, ownership, discovery, or progressive-disclosure changes before explicit user confirmation.

## 1. Collect current changes

Read staged, unstaged, and untracked file lists from Git and form their union. Keep all changed files visible, but classify infrastructure separately.

Infrastructure includes root and subtree `AGENTS.md`, `.agents/**`, directly routed normative docs, and `scripts/check-agent-context.sh`.

Read complete diffs for routing-control files and the validator. For large normative docs, read changed hunks first and expand only when ownership or contradiction cannot be resolved. Inspect application hunks only for documentation-sync signals such as endpoints, DTO contracts, entities/schema, security, package structure, and documented flows.

For a review of current changes only, stop and report that no infrastructure maintenance is required if no infrastructure changed and no application change triggers documentation sync.

For a requested audit of existing instructions or a proposal about their routing, continue even with a clean Git tree. Trace the requested routes to their owners, check the applicable rules and validation results, and report the findings within that scope.

## 2. Establish a validation baseline

Before running `scripts/check-agent-context.sh`, inspect the whole script if it changed. It must be read-only, repository-local, and limited to validation. It must not modify files or Git, use the network, install dependencies, run package/build tools, or invoke unknown repository scripts.

If safety is established, run it and record exact FAIL/WARN counts and messages. If not, continue report-only and state that the baseline is unavailable.

## 3. Assign one owner per changed fact

Use these owners:

| Fact | Owner |
|---|---|
| Repository-wide hard gate and shared routing | `AGENTS.md` |
| Backend or frontend hard gates and routing | `backend/AGENTS.md` or `frontend/AGENTS.md` |
| Scoped, directly applicable Codex convention | `.agents/guidance/**` |
| Branching Codex task with progressive disclosure | `.agents/skills/*/SKILL.md` |
| Optional branch-specific procedure | skill `references/*.md` |
| Current project state | `docs/roadmap/**` |
| Architecture snapshot | `docs/architecture/**` |
| Database snapshot | `docs/database/**` |
| Business/API flow | `docs/features/**` |
| Testing strategy | `docs/testing/**` |
| Machine-checkable invariant | `scripts/check-agent-context.sh` |

When consolidating instructions, compare the rules themselves. Verify that every required rule remains reachable from the relevant starting directory.

## 4. Review material findings only

Check changed owners and directly connected files for issues with practical severity at least 4/10:

- broken or obsolete paths;
- duplicate or conflicting owners within one platform;
- a required rule lost or made unreachable during a move;
- over-broad routing or lost progressive disclosure;
- dynamic sprint/level/status copied into static guidance or skills;
- skill name/description that misroutes discovery;
- unsupported trigger or glob metadata in guidance;
- project conventions incorrectly placed in `.codex/rules` instead of Codex guidance/skills;
- unnecessary infrastructure that fails the creation gate;
- contradictions along AGENTS → guidance/skills → references;
- missing documentation sync after an API/DB/security/architecture change.

Discard lower-severity observations.

## 5. New-infrastructure gate

Prefer updating an existing owner, adding a short routing pointer, adding optional detail to an existing skill reference, or adding a deterministic validator check.

A new file requires no existing owner plus all conditions for its type:

- Guidance: stable repeating convention, a clear scope and route, and a material problem if omitted.
- Skill: recurring task class, branching decisions, and real progressive-disclosure value.
- Reference: belongs to an existing skill, is needed only for some branches, and is substantial enough that inline content would harm routing.
- `AGENTS.md`: a stable subtree has distinct hard gates or routes that would be ambiguous or too broad in the parent. Keep detailed procedures in guidance or skills.
- Normative doc: stable single responsibility that would materially harm the nearest owner if merged, plus a direct routing owner.

For a temporary audit/plan, require an explicit retirement or conversion trigger.

Report every candidate as `accepted` or `considered, not created`, with the decisive conditions.

## 6. Memory migration check

Never use auto-generated memory as a source of truth. Before migrating memory content:

1. identify its existing owner from the ownership table and update that owner if one exists;
2. if no owner exists, run the content through the new-infrastructure gate above — missing ownership is not approval to create a file;
3. verify the fact against current repository files and confirm every referenced path still exists;
4. separate stable knowledge from sprint, task, status, or temporary-priority state;
5. check for contradictions with current owners and direct consumers.

Drop content that fails any check instead of preserving it for completeness.

## 7. Report before semantic changes

Default to report-only. Give the complete material finding list, each owner, minimal fix, scope boundary, and all infrastructure candidates. Apply only deterministic path corrections that do not alter semantics without waiting.

Stop for confirmation before changing routing tables, ownership, skill discovery descriptions, scope, or progressive disclosure.
Tell the user which proposed change needs their explicit approval before you can proceed.
If they deferred the decision, state that condition without asking them to decide now.

## 8. Apply confirmed fixes and validate

After confirmation, apply only reported fixes. Re-check those findings and direct contradictions introduced by the fix.

Re-inspect validator safety, run `bash scripts/check-agent-context.sh`, and compare baseline to the new FAIL/WARN result. Only messages absent at baseline and present after changes are newly introduced.

When routing changes, verify instruction discovery from the root and affected subdirectories. Check a representative task per affected scope, including a cross-cutting task when both subtrees are involved. Verify guidance selection, skill references and documentation sync. Distinguish prompt inspection from observed agent behavior.

## Final report

Report the Git state, affected infrastructure, application and roadmap files, routing checks, and available validation results. Compare the baseline with the result after any fixes.

When reviewing actual file or Git changes, or when you made changes, explicitly report the status of both commit and push. Mark any unverified status as unknown.
For an audit or proposal on a clean tree with no changes, stating that nothing changed is sufficient. Reading Git alone does not require a separate commit or push statement.
