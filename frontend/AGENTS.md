# Frontend instructions

Applies to `frontend/**`. Inherit root `AGENTS.md`. For design and integration
docs, search by heading, screen or route and read only the relevant entries.

## Commands (frontend/)

- Dev: `npm run dev`
- Build: `npm run build`
- Test once: `npm run test:run`
- Lint: `npm run lint`

## Hard gates

- FSD imports only downward: app > pages > widgets > features > entities > shared. Shared has no domain code; no empty slices.
- HTTP contracts define DTOs. All backend calls/server state use RTK Query `fetchBaseQuery`.
- Auth: Bearer JWT/localStorage; runtime session in `entities/session/`.
- Read relevant `frontend/CONVENTIONS.md` sections: Naming, State Ownership, React APIs, UI / Styling, Testing, RTK Query / API, Authentication, Error Handling, and Performance / Bundling.
- 401: shared normalizes; app listener clears token/session/cache; routing redirects. No refresh tokens.
- No external UI framework without explicit decision.
- Critical logic/flows need behavioral tests; trivial presentation has no mandatory tests.

## Before implementing or modifying frontend UI

Read relevant `docs/frontend/DESIGN.md` and `docs/frontend/design-reference/MANIFEST.md` entries. Use Stitch MCP only for their exact canonical project/screen.

## Before implementing or modifying frontend API-facing code

Read relevant `docs/frontend/integration/BACKEND_CONTRACT_INVENTORY.md` (HTTP) and `docs/frontend/integration/FRONTEND_INTEGRATION_MAP.md` (routes/readiness; §0 supersedes history). Executable backend wins conflicts; update inventory in the same task.

## Where to look

- Creating, moving, importing or reviewing frontend code → `.agents/guidance/frontend/fsd-conventions.md`
- Writing or reviewing tests or deciding whether coverage is required → `.agents/guidance/frontend/testing-conventions.md`
- Routes, dependencies, assets or build changes → `frontend/CONVENTIONS.md` → Performance / Bundling
- Documentation sync → `.agents/guidance/documentation-sync.md`
