# LLHelper

Paths are repository-relative. Read each applicable file before work unless
already in context. For tasks spanning backend and frontend, apply both.

- Backend work → `backend/AGENTS.md` (run, test, verify)
- Frontend work → `frontend/AGENTS.md` (dev, build, test, lint)

## Commands (repo root)

- Start both apps: `./scripts/dev.sh`
- Full pre-commit check: `bash scripts/check-all.sh` (reinstalls frontend dependencies, writes artifacts).
- Requirements and stages: `docs/testing/testing-strategy.md` → CI.

## Hard gates

- For planning, sprint progress, level, scope, priority or test timing, read the relevant heading of `docs/roadmap/current-sprint.md` fresh. Expand only when the question crosses sections. Its `## Sprint X.Y` header alone defines the current sprint. Never change it based on other docs or memory. Keep dynamic state out of static guidance and skills.
- Do not commit, push, delete branches, or modify remote resources unless explicitly requested.
- Include cleanup in one-PR branch permissions. After green merge-commit CI, remove authorized local/remote refs at the merged PR head. Preserve protected, shared, advanced or in-use branches and dirty worktrees.
- Warn early and before commit/push/deploy/execution about concrete hard-to-reverse effects with `## 🚨 Трудно или невозможно откатить`: name the trigger, affected data/users/systems, why code rollback fails, and recovery/compensation (or its absence). Examples: lossy migration/backfill, durable data/backup deletion, external payments/messages, secret publication, shared Git history rewrite. Do not flag ordinary reversible edits, local commits, additive migrations, or deployments with verified rollback by default. Keep commit and deployment risk distinct.
- Do not assume ideal architecture or DB design. Read `docs/architecture/current-architecture.md` for architecture facts and `docs/database/relationships.md` for relationship, constraint, index, or delete-policy facts only when needed.
- Do not expand beyond the currently documented level unless the user explicitly requests future planning.
- For changes to architecture, API behavior, schema, security, documented flows, frontend integration, tests or roadmap progress, follow `.agents/guidance/documentation-sync.md` and update the owning docs in the same task.
- Update only the normative owner of each changed fact; do not duplicate the same information across documents.

## Skills

Use the matching skill. Let it select detailed references as needed.

- Entity, migration, relationship, FK, index, constraint or timestamp decisions → `.agents/skills/database/SKILL.md`
- Backend test level or strategy → `.agents/skills/testing/SKILL.md`
- Before creating a design, planning, audit or decision document → `.agents/skills/design-decision/SKILL.md` to identify the existing owner
- Commit readiness → `.agents/skills/pre-commit-review/SKILL.md`
- Agent infrastructure maintenance → `.agents/skills/ai-infrastructure-review/SKILL.md`

## Documentation routing table

| Fact | Source of truth |
|------|-----------------|
| Current sprint / level | `docs/roadmap/current-sprint.md` (read fresh when scope or project status is relevant) |
| Levels and Done Criteria | `docs/roadmap/roadmap.md` |
| Future backlog / tech debt | `docs/roadmap/backlog.md` |
| Completed sprints | `docs/roadmap/changelog.md` |
| Current system architecture | `docs/architecture/current-architecture.md` (read only when actual architectural context is needed) |
| Current DB relationships | `docs/database/relationships.md` (read only when a relationship, constraint, index, or delete-policy fact is needed) |
| Learning flow | `docs/features/learning-flow.md` |
| AI generation flow | `docs/features/ai-generation-flow.md` |
| Backend conventions | `backend/CONVENTIONS.md` |
| Backend known issues | `backend/IMPROVEMENTS.md` |
| Frontend conventions | `frontend/CONVENTIONS.md` |
| Frontend design system (tokens, shell, screen registry) | `docs/frontend/DESIGN.md` |
| Frontend HTTP contract, DTOs, auth/errors, integration gaps | `docs/frontend/integration/BACKEND_CONTRACT_INVENTORY.md` (snapshot; backend code is authoritative) |
| Canonical Stitch screen → route → contract → readiness | `docs/frontend/integration/FRONTEND_INTEGRATION_MAP.md` (§0 current, §2–§7 historical; backend code is authoritative) |

## Roadmap usage

- Do not read the full roadmap for ordinary implementation tasks. Read it only for planning, prioritization, milestone evaluation, or Done Criteria.
