# Backend instructions

Applies to `backend/**`; inherit root `AGENTS.md`.

## Commands (backend/)

- Run with environment configured: `./mvnw spring-boot:run`
- Test: `./mvnw test`
- Build and verify: `./mvnw verify`

## Hard gates

- Controllers have no business logic; services own use cases and transactions.
- Never expose JPA entities through APIs.
- Liquibase owns schema; JPA maps it. Never use `ddl-auto: update`.
- Check authenticated ownership inside the transaction before mutation, unless architecture explicitly defines another policy.
- Test behavior changes: critical business logic needs service unit tests; critical HTTP contracts need `@WebMvcTest`.
- For naming, DTOs, database queries and migrations, and rate limiting, read the relevant sections of `backend/CONVENTIONS.md`.

## Where to look

For implementation, review or analysis, load only the matching entries.
Use root routing for architecture, DB snapshots, flows and known issues.

| Task | Read |
|---|---|
| JPA entities | `.agents/guidance/backend/entity-conventions.md` |
| Liquibase migrations | `.agents/guidance/backend/liquibase-conventions.md` |
| MapStruct mapping | `.agents/guidance/backend/mapstruct-conventions.md` |
| Backend tests | `.agents/guidance/backend/testing-conventions.md` |
| Schema, relationship, FK, index, cascade, constraint or timestamp decisions | `.agents/skills/database/SKILL.md` |
| Test strategy or level | `.agents/skills/testing/SKILL.md` |
| Documentation sync | `.agents/guidance/documentation-sync.md` |
