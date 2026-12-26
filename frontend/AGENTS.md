# Frontend instructions

Applies to `frontend/**`. Inherit root `AGENTS.md`. Find design and integration entries by heading, screen or route.

## Commands (frontend/)

- Dev: `npm run dev`
- Build: `npm run build`
- Test once: `npm run test:run`
- Lint: `npm run lint`

## Hard gates

- FSD imports only downward: app > pages > widgets > features > entities > shared. Shared has no domain code; no empty slices.
- HTTP contracts define DTOs. All backend calls/server state use RTK Query `fetchBaseQuery`.
- Auth: Bearer JWT/localStorage; runtime session in `entities/session/`.
- Read relevant `frontend/CONVENTIONS.md` sections by decision (Naming, State Ownership, React APIs, UI / Styling, Testing, Authentication, Error Handling, API and bundling below).
- 401: shared normalizes; app listener clears token/session/cache; routing redirects. No refresh tokens.
- No external UI framework without explicit decision.
- Critical logic/flows need behavioral tests; trivial presentation has no mandatory tests.

## Before implementing or modifying frontend UI

Read relevant `docs/frontend/DESIGN.md` and `docs/frontend/design-reference/MANIFEST.md` entries. Use Stitch MCP only for their exact canonical project/screen.

## Before implementing or modifying frontend API-facing code

Read relevant `docs/frontend/integration/BACKEND_CONTRACT_INVENTORY.md` (HTTP) and `docs/frontend/integration/FRONTEND_INTEGRATION_MAP.md` (routes/readiness; §0 supersedes history). Executable backend wins conflicts; update inventory in the same task.

## Where to look

- Frontend code analysis, planning and edits (including moves/imports) → `.agents/guidance/frontend/fsd-conventions.md` → Dependency direction. For API-to-UI work also read Shared boundary there and RTK Query / API in `frontend/CONVENTIONS.md` for DTO and endpoint ownership.
- Writing or reviewing tests or deciding whether coverage is required → `.agents/guidance/frontend/testing-conventions.md`
- Routes, dependencies, assets or build changes → `frontend/CONVENTIONS.md` → Performance / Bundling
- Documentation sync → `.agents/guidance/documentation-sync.md`
