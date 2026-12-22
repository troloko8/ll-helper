# Backlog

Задачи вне текущего спринта: будущие уровни, отложенные улучшения, технический долг. Текущий спринт: `docs/roadmap/current-sprint.md`. Общий план: `docs/roadmap/roadmap.md`.

> Объединяет детальные задачи Level 1–4 из `LL_Helper_Project_Roadmap.md` и старый `NEXT_TODO.md` (2026-07-30). Пункты не переоценивались на актуальность построчно — часть из них может уже быть частично сделана или устареть, см. пометки.

## Будущие этапы и отложенные задачи

### Next sprint kickoff — migrate task management to GitHub Projects

> **Порядок:** первая задача следующего спринта после закрытия Sprint 2.1 и до
> выбора или реализации остального scope этого спринта. Миграция меняет только
> управление работой и agent routing; она не добавляет продуктовый scope.
>
> **Контекст решения:** план согласован в Codex-чате 2026-10-30. При переносе
> этой задачи в `current-sprint.md` приложить immutable share link исходного
> чата, если sharing доступен; отсутствие ссылки не заменять пересказом как
> новым нормативным владельцем.

- [ ] Подготовить и согласовать migration manifest для
  `current-sprint.md`, `backlog.md`, `roadmap.md` и `changelog.md`: каждому
  пункту назначить одно действие `migrate`, `merge`, `keep normative`,
  `historical`, `drop obsolete` или `needs review`; не создавать GitHub Issues
  до проверки manifest и не импортировать дубликаты вслепую.
- [ ] Создать личный GitHub Project `LL Helper Development`, связать его с
  `troloko8/ll-helper`, определить минимальные поля и views для current sprint,
  backlog, blockers, decisions и completed work, а Sprint 2.1 представить
  milestone, не вводя фиктивные даты или iterations без реального timebox.
- [ ] Настроить минимально необходимый доступ Codex: официальный GitHub MCP с
  явно включёнными `issues`, `labels`, `projects`, `repos` и `pull_requests`
  toolsets и/или GitHub CLI со scope `project`. Секреты не хранить в
  репозитории; write/delete operations оставить подтверждаемыми.
- [ ] Провести пилот на 5–10 открытых задачах из backlog, проверить названия,
  acceptance criteria, статусы, поля, зависимости, связь Issue → PR → CI и
  доступ Codex; скорректировать модель до массовой миграции.
- [ ] После успешного пилота перенести актуальные открытые задачи текущего
  спринта и проверенный backlog в Issues/Project. Старую историю не превращать
  массово в созданные задним числом Issues: сохранить `changelog.md` и при
  необходимости создать один migration ledger для ранее выполненной части
  Sprint 2.1.
- [ ] Выполнить cutover владельцев: оставить `current-sprint.md` коротким
  индексом текущего спринта, цели, scope boundary и ссылок на Project/Milestone;
  сохранить в `roadmap.md` стабильные уровни и Done Criteria; удалить из
  Markdown только подтверждённые дубликаты task status после сверки GitHub.
- [ ] До семантических изменений agent routing применить
  `.agents/skills/ai-infrastructure-review/SKILL.md`, отдельно подтвердить
  изменение владельцев и затем синхронизировать `AGENTS.md`,
  `AGENTS.override.md`, `.agents/guidance/documentation-sync.md`, связанные
  skills/guidance и `scripts/check-agent-context.sh`. `.windsurf/**` не менять
  без явного запроса.
- [ ] Завершить миграцию только после проверки, что каждая актуальная открытая
  задача имеет ровно одного владельца, Markdown и GitHub не дублируют статус,
  Project доступен Codex либо имеет явный fallback, agent-context validator
  проходит, а приложение, backend, frontend, API и database behavior не
  изменились.

### Frontend — профиль автора

- [ ] При открытии ссылки на профиль с другим регистром перенаправлять на канонический адрес, например `/creators/Ivan` → `/creators/ivan`. Применять редирект только к именам, которые после приведения к нижнему регистру проходят действующую проверку slug.

### Future — Architecture Documentation

1. Создать ER-диаграмму текущей схемы БД (Mermaid, в `docs/database/relationships.md`), показать Content Layer + Learning Layer, включая реальные `CASCADE` и `NO ACTION` правила (см. `relationships.md` §6.3)
2. Обновить `docs/architecture/current-architecture.md` с ссылкой на ER-диаграмму
3. Подготовить архитектурную схему для портфолио/собеседований

### Future — AI Workflow & Agent Infrastructure

> ✅ **Существенно выполнено 2026-07-30**, вне исходного порядка (см. `changelog.md` → "AI Infrastructure Reorganization"). Ниже — то, что осталось после реорганизации.

**Группа 1: Понять архитектуру** — ✅ выполнено (root/backend AGENTS.md, rules с glob/model_decision, skills, workflows разделены и задокументированы)

**Группа 2: Создать skills**

- [ ] `create-test-file` skill — генерация unit + @WebMvcTest шаблона для модуля + `TestData` fixtures для нового entity
- [ ] `add-liquibase-migration` skill — шаблон changeset с правильным именованием и FK-стилем
- [x] `database` и `testing` skills созданы (2026-07-30) — покрывают часть этой группы; `create-test-file`/`add-liquibase-migration` как отдельные генерирующие skills пока не созданы

**Группа 3: Обновить workflows**

- [x] `pre-commit-review.md` обновлён — динамическое чтение `current-sprint.md` (2026-07-30)
- [ ] Создать `start-sprint.md` workflow — что проверяет перед началом нового спринта (создание `current-sprint.md` из backlog/roadmap, проверка что только один активный спринт)
- [ ] Создать `finish-sprint.md` workflow — перенос завершённых задач в `changelog.md`, незавершённых — в следующий спринт/`backlog.md`, проверка code/tests/docs перед пометкой "done"

## Level 1 — Vertical Full-Stack Flow (детали)

### Backend improvements

- **🔴 Добавить `@Transactional` на `CardServiceImpl.delete()` и `update()`** — оба метода делают несколько DB-запросов без транзакции (findById + findWithOwnerById + deleteById/save). Риск: при partial failure нет rollback
- **Добавить `deckId` валидацию при удалении/обновлении карты** — эндпоинты `DELETE /cards/{id}` и `PUT /cards/{id}` не проверяют, что карта принадлежит конкретному деку из контекста запроса. Вариант: добавить `card.getDeckId() == deckId` проверку, возможно рефактор URL на `/decks/{deckId}/cards/{cardId}`
- Pagination для `DeckCardResponse.cards` — при большом количестве карточек в деке
- Создать `CardWithDeckResponse` DTO — для endpoint'ов где нужна полная информация о deck вместе с card
- `cardCount` для Created/Discover и public-list `isEnrolled` реализованы одним агрегирующим запросом на коллекцию; контракт зафиксирован в inventory, итог Sprint 1.0 — в changelog.
- Заменить полный `UserResponse owner` в `PublicDeckListResponse` на compact owner (`id`, `username`, при необходимости `avatarUrl`); Created уже использует минимальный `OwnedDeckListResponse` без owner.

### Backend — Learning API, AI generation, User self-service

**Learning API:**
- [x] **Owner enrollment for private decks (implemented 2026-10-08):** a deck owner can create an ACTIVE enrollment for their own private deck and study it; every non-owner still receives `403`, and private decks remain absent from Discover and other users' Created lists. Backend authorization, owner CTA/navigation, service/controller/frontend coverage, `LEARN-01` inventory and Postman success/error cases were updated together. First enrollment remains `201`; duplicate enrollment remains `409`.
- `GET /api/v1/user-decks/{userDeckId}/study-cards?limit=10`
- `POST /api/v1/user-cards/{userCardId}/answer`
- `GET /api/v1/user-decks/{userDeckId}/progress`

**Review logic (минимум):** trim / lowercase / remove extra spaces + manual override

**Progress logic (Level 0):**
- `NEW` → 1 answered → `LEARNING`
- 2 correct → `REVIEWING`
- 3 correct in a row → `MASTERED`
- wrong → reset consecutive correct

**Level 1 — Learning scheduling:**
- Реализовать расчёт `nextReviewAt`.
- Добавить service unit test `review_shouldCalculateNextReview_basedOnDifficulty`.

**User self-service API:**
- `GET /api/v1/users/me` — implemented (Sprint 1.0 G-01; see `docs/frontend/integration/FRONTEND_INTEGRATION_MAP.md` §0.4/§0.7 and `docs/frontend/integration/BACKEND_CONTRACT_INVENTORY.md` USER-07).
- `PUT /api/v1/me`, `DELETE /api/v1/me` — separate self-service endpoints, not part of the G-01 decision; path not normalized to `/users/me` and remains open/deferred.
- При `DELETE /api/v1/me`: решить FK delete rules для `fk_users_auth_user`, `fk_decks_owner`. Варианты: soft delete (User/AuthUser/Deck помечаются deleted, FK остаются NO ACTION) — **рекомендовано**; hard delete + CASCADE; hard delete + RESTRICT

**Rate Limiting tests:** unit tests для `UserRateLimiter` — N запросов в пределах лимита, N+1 → exception, разные `RateLimitAction` независимы, TTL очищает buckets через 1 час, разные пользователи независимы, `checkLimitByUserId()`/`checkLimitByEmail()` независимы

### Frontend (Level 1)

> Corrected Phase 0.4C — stack/architecture below previously described a stale pre-implementation plan (TanStack Query/Axios, no Redux) that no longer matches `frontend/CONVENTIONS.md`. This is a point fix of this block only, not a full backlog review.

Стек: React + TypeScript + React Router 7 + RTK Query + Redux Toolkit (session state) — Axios удалён, см. `frontend/CONVENTIONS.md`.

Accepted Level 1 screens/actions — `docs/frontend/integration/FRONTEND_INTEGRATION_MAP.md` §0.1/§0.3/§0.10. Базовые Created/Discover, cardCount для коллекций, isEnrolled для Discover и видимый local Logout завершены в Sprint 1.0; результаты находятся в changelog и здесь повторно не планируются.

В Sprint 2.1 завершена frontend-часть, описанная в
`changelog.md`: основные страницы, их состояния и необходимые им API-
контракты. Refresh token, backend logout, social-функции и прочие Level 3
возможности остаются в backlog. Single-card AI остаётся optional и его успешная
проверка не заменяет manual smoke.

Архитектура: FSD (`app/pages/widgets/features/entities/shared`), см. `frontend/CONVENTIONS.md`.

Пока без: Storybook, e2e tests, микрофронтендов

### Performance (Level 1)

- **🔴 HIGH: JWT userId claim** — `SecurityUtils.getCurrentUserId()` делает 2 DB queries на каждый endpoint. Изменить `JwtService.generateToken()` (добавить `userId` claim), `JwtAuthenticationFilter` (извлекать `userId` из токена), `SecurityUtils.getCurrentUserId()` (читать из `SecurityContext`, 0 DB queries). **Breaking change:** старые токены перестанут работать. Обновить `UserRateLimiter` — заменить `checkLimitByEmail()` на `checkLimitByUserId()`

### Security (Level 1)

- **🔴 CRITICAL: IP-based rate limiting для `/auth/register`** — создать `IpRateLimiter.java` (аналогично `UserRateLimiter`), `AuthServiceImpl.register()` добавить `ipRateLimiter.checkLimit(ip, AUTH_REGISTER)`, extract IP через `HttpServletRequest.getRemoteAddr()`/`X-Forwarded-For`. Limit: 10 req/10 min per IP
- [ ] **Frontend dependency audit:** разобрать baseline `npm audit` от 2026-09-29 — 14 findings (1 low, 5 moderate, 8 high; прежний результат 13 уже устарел). В первую очередь проверить применимость direct `react-router-dom`, `vite` и `vitest`, затем transitive findings, разделяя production SPA risk и local/dev-tool risk. Обновлять зависимости точечно, изучать breaking changes, не применять слепой `npm audit fix`; после обновления запустить frontend build/lint/tests/bundle checks и повторный audit. Критерий закрытия: устранённые findings подтверждены audit, а каждый оставшийся имеет документированное обоснование применимости, mitigation, владельца и срок пересмотра.

### Database (Level 1)

- [ ] **Фиксировать успешный вход в `auth_users.last_login_at` с DB-owned timestamp.** Сейчас колонка nullable и нигде не обновляется, поэтому у всех пользователей остаётся `NULL`. После успешной проверки пароля `AuthServiceImpl.login()` должен выполнить отдельную DB-команду записи события входа, а значение времени должна вычислять PostgreSQL через `CURRENT_TIMESTAMP` (не `Instant.now()` в Java и не обычный default/row trigger, который не способен определить факт успешной аутентификации). Предпочтительно инкапсулировать обновление в специализированном repository query или DB function и не разрешать менять поле через обычный JPA `save`; `last_login_at` привести к `TIMESTAMPTZ`/`Instant`. Неуспешный логин и обычная проверка JWT не должны менять поле. Отдельно зафиксировать, считается ли выдача токена при регистрации первым входом. Покрыть тестами успешный вход, неверный пароль и выбранную семантику регистрации.
- **Migration rollback tests** — документировать какие миграции rollback-safe (V2–V10: проверить `liquibase:rollback`, если невозможен — комментарий в migration)

### AI Workflow (Level 1)

Level 1 закрывается проверкой существующих project skills и routing на завершённом изменении; отдельные prompt-обёртки не создаются, потому что дублируют `pre-commit-review`, `testing`, `design-decision` и documentation-sync. Специализированная дальнейшая автоматизация остаётся в Sprint 2.2.

## Level 2 — Portfolio / Interview-ready (детали)

### Proposed Sprint 2.2 — Architecture Quality & AI Workflow Exploration

- [ ] **Измерить cohesion текущего backend-кода:** выбрать и зафиксировать
  воспроизводимую методику, снять baseline по релевантным классам и определить
  кандидатов на улучшение. Метрика служит диагностикой, а не самостоятельным
  основанием для массового рефакторинга.
- [ ] **Выполнить точечный рефакторинг по LCOM:** использовать результаты
  cohesion baseline, выбрать ограниченный набор классов с подтверждённой
  проблемой ответственности, сохранить поведение regression-тестами и повторно
  измерить результат. Не оптимизировать LCOM ценой ухудшения понятности или
  искусственного дробления доменной логики.
- [ ] **Исследовать spec-driven development:** сравнить актуальные подходы и
  инструменты, практические результаты, ограничения и стоимость; определить,
  какие элементы применимы к LLHelper, и записать явное решение `adopt`,
  `pilot` или `reject` без внедрения нового обязательного процесса по итогам
  одного обзора.
- [ ] **Провести ограниченный пилот Reslop:** применить инструмент к одному
  реальному LLHelper diff, сравнить review/plan/repair/verify с существующими
  `pre-commit-review` и repository checks, зафиксировать пользу, риски и
  стоимость. До положительного результата пилота не делать Reslop обязательной
  частью workflow.
- [ ] **Провести ограниченный пилот `/grill-me` перед планированием одной
  неоднозначной Level 2 задачи:** использовать проектный skill
  `.agents/skills/grill-me/SKILL.md` до написания spec или implementation plan и
  сравнить с обычным planning flow. Зафиксировать число найденных существенных
  допущений или изменённых решений, количество раундов и вопросов, затраченное
  время, нерелевантные вопросы и последующую requirement-related переделку.
  После пилота принять решение `adopt`, `adjust` или `reject`; до этого не
  делать интервью обязательным и не считать количество вопросов метрикой
  качества само по себе.

**Architecture cleanup:** чистая доменная структура, clean service responsibilities, transaction boundaries, no fat controllers, no entity leakage, consistent DTOs/naming

- [ ] **Согласовать семантику статусов learning enrollment:** решить, должны ли `PAUSED`/`ARCHIVED` запрещать detail, study и review. После фиксации решения в `docs/features/learning-flow.md` централизовать проверку в одном helper (например, `requireActiveEnrollment()`), чтобы learning endpoints применяли единое правило. Это отдельное Level 2 изменение поведения, не задача Level 1.

**Database quality:** Liquibase fully adopted, `ddl-auto=validate`, indexes, unique constraints, FK checked, cascade strategy documented
- Unique constraints и indexes уже описаны нормативно в `docs/database/relationships.md` §7–8 — не дублировать точные имена таблиц/колонок здесь
- Проверить и реализовать pending index из `docs/database/relationships.md` §8 (`idx_ucp_next_review`); индекс `(user_id, status)` для `user_deck_progress` закрыт в V11 как часть G-06, `idx_cards_deck_id` — в V12 вместе с агрегированным `cardCount`.

**Индексация БД:**

- Текущий нормативный список реализованных и pending indexes находится в `docs/database/relationships.md` §8. Не дублировать его здесь.
- Дополнительные кандидаты, требующие проверки через реальные запросы и `EXPLAIN ANALYZE`:
  - `idx_decks_owner(owner_id)` — для выборки Deck по владельцу.
  - `idx_ucp_due_cards(user_deck_progress_id, status, next_review_at)` — составной индекс для spaced-repetition выборки due cards.
- [ ] **Масштабирование Discover/DECK-03 при большом каталоге:** вернуться к
  оптимизации, когда репрезентативные данные приблизятся к порядку 100 тыс.
  публичных колод / 1 млн карточек либо `EXPLAIN (ANALYZE, BUFFERS)` и production
  p95 покажут, что default-запрос без controls агрегирует или сортирует большую
  часть каталога. Сохранить один HTTP/page-контракт, но рассмотреть отдельный
  repository fast path для `q/language/enrolled = null` + `sort=NEWEST`: сначала
  выбрать страницу deck IDs с ранним `LIMIT/OFFSET`, затем загрузить owner,
  `cardCount` и ACTIVE enrollment только для выбранных колод. Универсальный
  запрос оставить для поиска, фильтров и `CARD_COUNT_DESC`. Проверить кандидаты
  индексов: partial B-tree по публичным колодам `(created_at DESC, id DESC)`,
  partial B-tree `(lower(title), id)` для title-sort и `pg_trgm` GIN по
  `lower(decks.title)` / `lower(users.username)` для literal substring search.
  При глубоких страницах отдельно оценить cursor/keyset pagination. Решение
  принимать только после сравнения планов всех sort modes на реалистичных данных;
  закрепить результат PostgreSQL repository tests.
- Добавлять дополнительные индексы только после подтверждения query pattern и отсутствия подходящего существующего индекса.

**Security:** authentication vs authorization, JWT structure, password hashing, Spring Security filter chain, SecurityContext, protected endpoints, ownership checks, CORS

**Security Standards (декларативная безопасность):**
- Мигрировать с императивных ownership checks на `@PreAuthorize`:
  - `UserServiceImpl.updateUser()`/`deleteUser()` — заменить `validateUserOwnership()` на `@PreAuthorize("@userSecurity.isOwner(#userId)")`
  - `CardServiceImpl.createCard()`/`bulkGenerate()` — заменить `validateDeckOwnership()` на `@PreAuthorize("@deckSecurity.isOwner(#deckId)")`
- Создать security beans: `@Component DeckSecurity`, `@Component UserSecurity`, `@Component CardSecurity`
- Централизовать ownership logic в переиспользуемых методах
- Role-based access: admin может редактировать любые ресурсы
- Рассмотреть custom `@OwnershipRequired` аннотацию
- **🔴 N+1 в ownership validation:** текущий подход делает 2 запроса (1 ownership check, 1 бизнес-логика). Решения: оптимизировать императивный код (загрузить entity один раз), кэш, или AOP
- Rule-файл с примерами Level 0-1 vs Level 2+ подходов, migration guide, SpEL expressions, решение N+1 — материал для этого уже частично в этом backlog-пункте; отдельный `.windsurf/rules/security-standards.md` создавать по необходимости, когда миграция на `@PreAuthorize` реально начнётся (см. `backend/AGENTS.md` за текущими hard gates)

**Rate Limiting (Advanced):**
- IP-based rate limiting — extract IP, обработка `X-Forwarded-For`/`X-Real-IP`
- Distributed rate limiting (Redis) — замена Caffeine, `INCR` + `EXPIRE`, Lua для atomic operations
- Global rate limits — 100 req/min per user, 20 req/min per IP (anonymous)
- [ ] Отделить лимит одиночной AI-генерации от ручного создания карточек: добавить `RateLimitAction.CARD_GENERATE` для `POST /api/v1/card-generations` (ориентир — 10 генераций в час на пользователя) вместо общего bucket `CARD_CREATE`; после переноса authenticated rate limiting на `userId` применять этот лимит через `UserRateLimiter.checkLimitByUserId()`
- Rate limit headers — `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`
- `UserRateLimiter.reset(email, RateLimitAction)` — explicit bucket clearing method + `reset_shouldClearBucket_whenCalled` test (currently `@Disabled` in Level 0 test suite)

**Testing — Integration (Testcontainers PostgreSQL):**
- Настроить `@Testcontainers`, `@ServiceConnection`, `PostgreSQLContainer`

**Level 2 — Integration testing:**
- `nextReviewAt` scheduling: проверить сохранение и выбор due cards через PostgreSQL/Testcontainers.
- `LearningFlowIntegrationTest.java` — полный flow: создать user → deck → cards → enroll → study-cards → review → повторный enroll → 409
- Ownership/security tests: User A создаёт deck, User B не может изменить/удалить (403), неавторизованный запрос (401)
- Database constraints tests: Liquibase применяет все migrations, unique/FK constraints, фактические `ON DELETE CASCADE`/`NO ACTION` rules (см. `relationships.md` §6.3), TIMESTAMPTZ, triggers на `updated_at`
- Race-condition сценарии: два одновременных enroll → один проходит, второй 409 через `DataIntegrityViolationException`
- `@WebMvcTest` для контроллеров — полный набор статусов (400/401/403/404/409)
- `@DataJpaTest` для custom queries: find cards due for review, find progress by user/card, count mastered, unique constraint, сортировка+limit
- Coverage reports (JaCoCo), migration rollback tests

**Testing — разделение Unit/Slice и Integration:**
- Naming: `*Test` (Surefire, unit/slice) vs `*IT` (Failsafe, integration) — пример: `LearningServiceImplTest` vs `LearningFlowIntegrationIT`
- Maven Failsafe plugin — привязать к `integration-test`/`verify` фазам, `<includes>**/*IT.java</includes>`
- `./mvnw test` — unit/slice tests + один Level 0 `ApplicationContextLoadsTest` с Testcontainers; `./mvnw verify` — всё выше + полный набор `*IT` через Failsafe

**CI (GitHub Actions) — порядок и оптимизация:**
- Триггеры: `push`/`pull_request` на `main`
- Порядок: build → unit/slice tests (fail-fast) → integration tests (после успешных unit) → отчёт (обязательный статус для merge)
- Кэш `~/.m2/repository` по хэшу `pom.xml`
- Параллельность независимых групп тестов внутри unit-стадии
- E2E — только на PR в `main` или перед деплоем
- Quality gates (после стабилизации CI): JaCoCo threshold, Checkstyle/SpotBugs, branch protection

**API Documentation:** OpenAPI/Swagger

**DevOps:** Dockerfile backend/frontend, `docker-compose.yml`, `.env.example`, GitHub Actions (build + tests)

**Frontend:** Stable UI (loading/error states, form validation, protected routes, API error handling, responsive layout, reusable components). Тесты (RTL): Login form, Deck form, Study card component

**AI Workflow Level 2:**
- Скрипты: `/scripts/ai-context.sh`, `/scripts/changed-files.sh`, `/scripts/generate-ai-review-context.sh`
- `/docs/process/pre-commit-checklist.md`
- Semi-automated Postman: AI получает controller files → обновляет коллекцию → ручная проверка

## Level 3 — Production Candidate (детали)

**Frontend performance — отложенные пункты 6–8:**

- [ ] **6. Brotli:** включить на hosting/CDN с gzip fallback; проверить `Content-Encoding`, `Vary: Accept-Encoding`, MIME types и фактические transfer sizes. Не ограничиваться генерацией `.br` файлов без server negotiation.
- [ ] **7. Prefetch:** по измерениям реальных переходов выбрать вероятные следующие маршруты; проверить выигрыш latency и лишний трафик на mobile/ограниченной сети. Не предзагружать все lazy pages автоматически.
- [ ] **8. Регулярный bundle monitoring в CI:** сохранять отчёты и сравнивать размеры/дубли зависимостей с baseline в PR. Использовать существующий `bundle:check`, не создавать вторые лимиты. Локальный build gate и разовый анализ графа уже входят в базовую реализацию; автоматический history/PR monitoring — этот follow-up.

**Product:** Landing page · Onboarding · Public/private decks · Share by link · Copy deck · Edit own enrolled deck/overrides · Better AI generation preview · Generation retry/error recovery · Basic user settings · Better progress dashboard

**Backend:** `StudySession`/`StudySessionAnswer` entity · AI generation history · AI prompt versioning · Refresh tokens · Monitoring basics · Pagination everywhere · Soft delete where needed · Copy/fork модель для enrolled decks (snapshot при enroll)

**Logging (API-wide):**
- Полноценное логирование всех API endpoints (request: method/path/query/userId; response: status/duration)
- Structured logging (JSON), единый формат для production
- Correlation ID / Request ID через MDC
- Логирование ключевых событий: auth, AI generation, bulk failures, ownership violations, rate limit exceed, ошибки
- Отдельный лог-уровень для OpenAI вызовов (latency, tokens, retry count)
- Централизованный сбор логов (ELK / Loki / CloudWatch)

**Rate Limiting (Production):**
- Rate limit headers по IETF draft
- Adaptive rate limiting — dynamic limits по нагрузке, circuit breaker для AI provider, backpressure для bulk
- Monitoring & metrics — Prometheus (`rate_limit_exceeded_total`, `rate_limit_remaining`), Grafana, alerting

**Admin & Audit:**
- Audit log для изменений User/Deck/Card (who, what, when, old_value, new_value)
- Отдельный admin API (`/api/v1/admin/users/{id}`, `/api/v1/admin/decks/{id}`) с отдельными правами
- Admin role — редактирование/удаление любых ресурсов
- [ ] **Production hard purge и повторная оценка Deck/Card FK policy:** до
  появления admin/maintenance purge определить retention и единственный
  привилегированный physical-delete path для soft-deleted Deck/Card. Purge
  разрешать только после транзакционной блокировки и повторной проверки, что для
  Deck отсутствуют любые `UserDeckProgress`, а для Card — любые
  `UserCardProgress`; возраст `deleted_at` сам по себе не разрешает удаление
  learner data. Зафиксировать audit event, операционное восстановление из backup
  и поведение при concurrent enrollment/card-progress provisioning. Повторно
  оценить, оставлять ли текущие `ON DELETE CASCADE` как механизм уже разрешённого
  purge или заменить learning-data FK на `RESTRICT` с явным порядком очистки;
  подтвердить выбранную схему PostgreSQL integration tests. До принятия этого
  Level 3 решения обычные owner DELETE не должны физически удалять Deck/Card со
  связанными learner records.

**AI Level 3 — архитектура генерации карточек и интеграция с OpenAI**

- [ ] **Cancel для Bulk AI.** Добавить серверную отмену массовой генерации
  и кнопку Cancel в интерфейсе. Определить, что происходит с уже созданными
  карточками и запросом к провайдеру, который уже выполняется. Проверить,
  что после подтверждения отмены сервер не запускает генерацию оставшихся
  карточек, а интерфейс показывает фактический результат. Прерывания
  ожидания HTTP-ответа в браузере недостаточно.

- [ ] **Провести архитектурный разбор, сравнить варианты на измерениях и
  внедрить проверенные улучшения одиночной и массовой генерации.** Исходное
  поведение описано в [AI generation flow](../features/ai-generation-flow.md).
  - [ ] Проследить путь от ввода слова и языковой пары до сохранённой карточки.
    Разграничить ответственность шаблона промпта, клиента OpenAI, разбора
    ответа, проверки содержимого и сохранения. Определить, как связать историю
    генераций с версией промпта, моделью и параметрами без записи секретов.
  - [ ] Сформулировать требования к определению, переводу, синонимам и примерам.
    Сравнить текущий промпт, версионируемые шаблоны и структурированный ответ
    по схеме. Определить проверки backend до записи, поведение при неполном
    или некорректном ответе и правила повторов при таймаутах и лимитах.
    Оценить необходимость резервного провайдера отдельно.
  - [ ] **Техдолг — границы синонимов с запятыми.** Промпт в `OpenAiProvider`
    запрашивает три синонима. `AiResponseParser` читает JSON в `AiCardData`,
    а `CardMapper` передаёт список в карточку. Запятая внутри строки допустима.
    В тестовом примере `["yes, indeed", "sure"]` два элемента. Редактор
    показывает их как `yes, indeed, sure`. PR #37 сохраняет исходный массив
    при правке только перевода. При ручной правке списка разделение по всем
    запятым всё ещё может превратить два элемента в три.
    - [ ] Определить, что считать отдельным синонимом, как отличать фразу
      от нескольких вариантов в одной строке и что делать, если подходящих
      синонимов меньше трёх. Согласовать промпт, серверную проверку и редактор.
      Обеспечить редактирование отдельных значений без потери границ.
    - [ ] Проверить одиночную и массовую генерацию, сохранение и повторное
      открытие. При замене только `sure` на `certainly` ожидается
      `["yes, indeed", "certainly"]`. Покрыть также дубли, пустые строки,
      список из 20 элементов с внутренней запятой и превышение лимитов.
  - [ ] **Автоматические тесты без внешних вызовов.** На фиксированных ответах
    проверить сборку запроса, разбор JSON, ошибки схемы и содержимого,
    частичный успех партии и отсутствие дублей при повторе. Проверить, что
    невалидная карточка не сохраняется, а успешные результаты не теряются.
  - [ ] **Отдельные замеры на реальном OpenAI API.** Задать бюджет, набор
    языковых пар, слов, фраз и неоднозначных случаев. Снять исходные показатели
    и повторить прогоны на одинаковых входах, меняя по одному фактору.
    Оценить вручную точность перевода, уместность синонимов и естественность
    примеров по общей шкале. Измерить долю пригодных карточек, ошибки, повторы,
    задержку p50/p95, токены и стоимость одной пригодной карточки.
    Платные прогоны запускать отдельно от обычного CI.
  - [ ] **Критерий завершения.** Зафиксированы воспроизводимые результаты
    сравнения с исходным вариантом, выбранная архитектура, компромиссы и
    условия отката. Решение для синонимов реализовано и проверено сквозным
    сценарием. Обновлены описание AI-потока и затронутые контракты.

**Testing:** больше integration tests · frontend integration tests · Playwright basics · security tests forbidden access · AI service mocked tests

**DevOps:** Real deployment · Staging/prod configs · DB backup · Logs · Health checks · Basic monitoring

- [ ] **Изучить теорию CI/CD:** уметь объяснить pipeline/job/step, триггеры
  `pull_request` и `push`, отличие запуска workflow от branch protection и
  required checks, а также назначение cache, artifacts, secrets и deployment
  gates; сопоставить теорию с CI LLHelper.

- [ ] **Разобраться с `.github/CODEOWNERS` и закрепить на коротком примере:**
  понять синтаксис путей и порядок совпадений, автоматический запрос ревью,
  отличие code ownership от прав доступа и связь с branch protection/ruleset;
  подготовить минимальный пример для LLHelper с владельцами backend, frontend
  и GitHub-конфигурации, не внедряя его и не меняя настройки репозитория без
  отдельного решения.

**AI Workflow Level 3:** Pipeline-скрипт `project-review` (git diff + changed files + controllers + DTOs + migrations + tests + docs). PR template: What changed / DB changes / API changes / Tests / Postman updated? / Docs updated? / AI review done?

- [ ] **Учебный техдолг — проверить и улучшить Codex context architecture по
  актуальным рекомендациям OpenAI.** Разобрать существующее решение LLHelper как
  практический материал, сохранить работающую progressive-disclosure модель и
  внести изменения только после отдельного подтверждённого решения.
  Критерии выполнения:
  - [ ] Сделать основные команды запуска, build, test и lint заметными из
    базового Codex-контекста: определить короткую точку входа и ссылку на полный
    quality gate, не дублируя подробные команды между `AGENTS.md`, skills и
    testing-документацией.
  - [ ] Сопоставить текущую цепочку `AGENTS.override.md` → ручное чтение
    `AGENTS.md` со стандартным discovery и precedence Codex; проверить её на
    root/backend/frontend сценариях и принять документированное решение —
    упростить цепочку либо сохранить адаптер как обоснованный слой совместимости
    с Windsurf.
  - [ ] Определить лёгкий шаблон task-specific workstream map для крупных
    cross-cutting задач: workstream → затронутые системы и нормативные owners →
    общие решения и зависимости → ответственный за интеграцию → guardrails →
    нужный контекст → handoff → проверки и completion evidence. Проверить
    шаблон на одной ограниченной Level 3 задаче и не создавать постоянный
    отдельный документ, если достаточно execution plan или task artifact с
    явным lifecycle.
  - [ ] До изменений перечитать актуальную официальную документацию OpenAI по
    `AGENTS.md`, skills и progressive disclosure; отделить обязательное
    поведение Codex от проектных соглашений LLHelper.
  - [ ] После изменений запустить `bash scripts/check-agent-context.sh`, проверить
    размеры автоматически загружаемого контекста, отсутствие дублирующих owners
    и корректную маршрутизацию на репрезентативных backend, frontend и
    cross-cutting запросах.

- [ ] **Учебный пилот границ и stop-условий Codex skills.** Цель — научиться
  отличать выбор skill по `description` от условий остановки её workflow и
  проверить все существующие project-local skills LLHelper на реальных запросах.
  Критерии выполнения:
  - [ ] Перечитать актуальные официальные материалы OpenAI по созданию и
    тестированию skills, включая `$skill-creator`; выписать минимальные элементы
    `SKILL.md` (name, точная activation description, шаги, входы и результат) и
    объяснить, что текстовое stop-условие не является механическим permission
    gate вместо sandbox, approval или command rule.
  - [ ] Отдельно разобраться в методике тестирования: как подготовить
    positive, negative и stop-запросы, задать ожидаемое поведение, провести
    пробные запуски в изолированной read-only среде и по trace/ответу отличить
    «skill не выбрана», «выбрана не к месту» и «выбрана, но не остановилась».
    Сравнить ручной тест с актуальными средствами eval/validation OpenAI,
    записать воспроизводимые шаги и критерии pass/fail; не считать одну только
    проверку синтаксиса `SKILL.md` тестом активации или stop-поведения.
  - [ ] Для одной существующей skill сначала составить три тестовых запроса:
    подходящий (skill должна примениться), неподходящий (не должна примениться)
    и граничный (должна остановить workflow или запросить недостающее решение).
    Записать ожидаемое и наблюдаемое поведение без изменений продуктового кода.
  - [ ] На этом примере уточнить `description` и одно конкретное stop-условие
    только если проверка выявила проблему: что вызвало остановку, какая работа
    не должна продолжаться и какой вопрос или evidence нужен для возобновления.
    Повторить все три запроса и подтвердить исправление.
  - [ ] Проверить все существующие `.agents/skills/*/SKILL.md`: для каждой
    зафиксировать положительный и отрицательный activation case, а также
    осмысленный stop case, если её workflow имеет границу полномочий, scope,
    недостающего решения или обязательного evidence. Не придумывать
    искусственный stop для простой skill; зафиксировать, когда он не нужен.
  - [ ] Исправить найденные слишком широкие или узкие descriptions, ошибочную
    маршрутизацию references и отсутствующие осмысленные stop-условия в
    соответствующем владельце; не размножать одинаковые hard gates между
    skills и `AGENTS.md`. После каждого изменения повторить три сценария для
    затронутой skill и записать результат в краткой матрице evidence.
  - [ ] Сравнить встроенный `$skill-creator` с потребностями LLHelper. Если
    повторяемый проектный workflow создания skills действительно не покрыт,
    спроектировать и создать узкую project-local skill с минимальным чеклистом:
    владелец и область применения, точная activation description, необходимые
    inputs, шаги, stop-условия только по делу, output и проверки positive /
    negative / stop. Если встроенного инструмента достаточно, использовать его
    и не создавать дублирующую skill; обоснование решения записать.
  - [ ] Для всех изменённых skills проверить структуру и маршрутизацию через
    `bash scripts/check-agent-context.sh`; отдельно сообщить, какие сценарии
    реально запускались, а какие нельзя было проверить в текущей среде.

### Учебный пилот connector и MCP в Codex

**Цель:** руками проверить два способа получить внешние данные: готовый
connector и собственный MCP server. Сравнить их с передачей файлов и обычным
контекстом задачи, не вводя постоянную интеграцию без доказанной пользы.

- [ ] Выбрать один доступный одобренный connector с безопасным read-only
  источником (например, GitHub) и выполнить запрос к конкретному документу,
  issue или PR; проверить происхождение ответа, область доступа и поведение при
  отсутствии подключения. Не считать настройку доступа из будущего kickoff
  выполненной только из-за этого учебного опыта.
- [ ] Создать минимальный локальный MCP server на синтетических данных с одним
  read-only tool; подключить его к отдельной тестовой конфигурации Codex,
  проверить discovery, успешный вызов, неверный аргумент и отключение сервера.
- [ ] Сопоставить connector, MCP и прикреплённый файл: кто владеет данными,
  когда они обновляются, какие права нужны и что попадёт в evidence. Не
  передавать секреты и не выполнять записи во внешние системы.
- [ ] По итогам удалить или отключить тестовое подключение и решить, нужен ли
  какой-либо из вариантов LLHelper постоянно.

### Учебный пилот scheduled automation в Codex

**Цель:** освоить запуск повторяемой задачи по расписанию отдельно от skill,
плагина и CI на безопасной read-only проверке LLHelper.

- [ ] Выбрать короткую проверку с определёнными входами, временем запуска,
  форматом отчёта и условием уведомления; объяснить, почему она уместна по
  расписанию, а не при каждом PR или ручном запросе.
- [ ] Создать тестовую automation, выполнить не менее двух запусков, проверить
  отчёты, ошибки и отсутствие дублирующих уведомлений; при необходимости
  вызвать существующую skill, чтобы различить `как` и `когда`.
- [ ] Проверить изменение расписания, приостановку и удаление automation;
  зафиксировать права, владельца и стоимость выполнения. Не оставлять
  учебный запуск активным после эксперимента без отдельного решения.

### Пилот Codex-плагина для workflow LLHelper

**Цель:** создать и проверить LLHelper-specific plugin, который
упаковывает стабильный проектный workflow Codex для повторного
использования и возможного распространения.

Этапы и критерии выполнения:

- [ ] Выбрать один стабильный и узкий LLHelper workflow, который имеет
  смысл переиспользовать и распространять как плагин.
- [ ] Определить границы плагина: что остаётся в `AGENTS.md`, что
  упаковывается в skill, а что при необходимости требует connector или
  MCP.
- [ ] Создать минимальный плагин с manifest, одним или несколькими
  связанными skills и только необходимыми зависимостями.
- [ ] Проверить локальную установку, активацию, позитивные и негативные
  trigger-сценарии, границы разрешений и удаление плагина.
- [ ] На безопасном тестовом сценарии вызвать skill плагина из scheduled
  automation после отдельного пилота расписания; проверить, что активация
  плагина не создаёт расписание сама и что удаление тестовой automation не
  удаляет плагин.
- [ ] Не включать в плагин секреты, токены, персональные пути и
  ненужные широкие разрешения.
- [ ] Задокументировать назначение, установку, зависимости, границы и
  примеры запросов к плагину.
- [ ] После пилота принять отдельное решение: оставить плагин локальным,
  распространять внутри команды или готовить к публикации.

- [ ] **Учебный пилот verification contract в YAML для Codex.** Цель — на
  ограниченном примере LLHelper освоить YAML как машиночитаемое definition of
  done, понять его место рядом с `AGENTS.md`, skills, roadmap и CI и проверить,
  уменьшает ли контракт неоднозначность завершения задачи.
  Критерии выполнения:
  - [ ] Отличить team-defined verification contract от встроенной конфигурации
    Codex: зафиксировать, что произвольный YAML не обнаруживается автоматически
    и должен подключаться через явную маршрутизацию или исполняющий валидатор.
  - [ ] Выбрать одну ограниченную Level 3 задачу для пилота и до реализации
    описать, какую конкретную проблему должен решить контракт и почему обычных
    acceptance criteria в roadmap для этого примера недостаточно.
  - [ ] Спроектировать минимальную схему с полями `applicability`,
    `required_context`, `checks`, `invariants`, `thresholds`, `exit_conditions`,
    `evidence` и `failure_behavior`; определить обязательные поля, допустимые
    значения и версионирование схемы.
  - [ ] Создать один тестовый контракт в согласованном каталоге
    `.agents/contracts/` без переноса в него нормативных архитектурных,
    продуктовых или database-фактов из существующих owners.
  - [ ] Добавить минимальную явную маршрутизацию из подходящего `AGENTS` или
    skill и проверить позитивный, негативный и пересекающийся applicability-
    сценарии: контракт выбирается только для нужной задачи, а конфликтующие
    требования не объединяются молча.
  - [ ] Реализовать небольшой валидатор или dry-run runner, который читает
    контракт, проверяет схему, показывает запланированные checks и завершает
    работу явной ошибкой при неизвестном поле, отсутствующем evidence или
    нарушенном threshold; не давать YAML возможность запускать произвольные
    непроверенные команды.
  - [ ] На одном контролируемом примере собрать evidence с командами, exit
    codes и краткими результатами; подтвердить, что failed или skipped
    обязательная проверка запрещает статус завершения и приводит к ожидаемому
    `failure_behavior`.
  - [ ] Проверить отсутствие дублирования с `AGENTS.md`, skills, CI,
    testing-документацией и roadmap, затем запустить
    `bash scripts/check-agent-context.sh` и релевантные тесты валидатора.
  - [ ] По результатам проверок указать один итог (`pass`, `fail` или `blocked`)
    и дать ссылки на фактические результаты, подтверждающие этот итог.
  - [ ] На той же задаче сравнить YAML-контракт с обычным текстовым чек-листом
    по понятности, повторяемости и риску ошибочно объявить задачу завершённой.
  - [ ] Вводить контракт как обязательную проверку CI только по отдельному решению.
  - [ ] После пилота принять и записать решение: оставить один переиспользуемый
    контракт, использовать YAML только для сложных workstreams или удалить
    эксперимент, если его стоимость выше пользы; не создавать отдельный YAML
    для каждой обычной задачи по умолчанию.

- [ ] **Пилот многоуровневой конфигурации Codex.** Цель — создать и
  проверить безопасную проектную `.codex/config.toml` для LLHelper.
  Критерии выполнения:
  - [ ] Определить подходящие для LLHelper настройки модели, reasoning
    effort, approval policy, sandbox и MCP.
  - [ ] Создать минимальную проектную `.codex/config.toml`.
  - [ ] Проверить наследование пользовательской `~/.codex/config.toml`.
  - [ ] Проверить, что проектные настройки переопределяют
    пользовательские.
  - [ ] Проверить временное переопределение через Codex app и CLI.
  - [ ] Проверить одинаковое поведение в Codex app, CLI и IDE extension.
  - [ ] Убедиться, что конфигурация загружается только для trusted
    project.
  - [ ] Проверить итоговую конфигурацию через `/status` и
    `/debug-config`.
  - [ ] Не добавлять секреты и персональные пути в репозиторий.
  - [ ] Задокументировать результаты пилота и принятые настройки.

### Пилот Sandbox, Permission Profiles и Approval Policy

**Цель:** на практике исследовать и протестировать управление
разрешениями Codex на примере LLHelper, а затем выбрать безопасную
конфигурацию для повседневной разработки.

Этапы и критерии выполнения:

- [ ] Изучить различия между Sandbox, Permission profile, Approval policy и
  managed requirements.
- [ ] Проверить встроенные профили `:read-only`, `:workspace` и
  `:danger-full-access`.
- [ ] Создать тестовую проектную `.codex/config.toml`.
- [ ] Создать профиль `llhelper-dev` для обычной разработки.
- [ ] Создать профиль `llhelper-review` для безопасного read-only анализа.
- [ ] Создать профиль `llhelper-ci` для неинтерактивной проверки
  проекта.
- [ ] Разрешить `llhelper-dev` изменять только workspace LLHelper.
- [ ] Запретить профилям доступ к `.env`, секретам и личным директориям
  пользователя.
- [ ] Проверить запуск backend- и frontend-тестов внутри Sandbox.
- [ ] Проверить поведение при попытке чтения и изменения файлов вне
  LLHelper.
- [ ] Провести учебный эксперимент с узким внешним writable root: сначала
  подтвердить, что для project-local cache/fixtures дополнительное разрешение
  не требуется; затем создать отдельный временный каталог вне LLHelper,
  воспроизвести запрет записи, добавить только этот каталог в профиль
  `llhelper-dev`, проверить успешную запись внутри него и сохранение запрета для
  соседней директории. Не смешивать permission profiles со старым
  `sandbox_workspace_write.writable_roots`; после эксперимента удалить каталог
  и разрешение, если постоянная внешняя запись не обоснована.
- [ ] Проверить работу с выключенной сетью.
- [ ] Отдельно протестировать доступ только к разрешённым доменам,
  например GitHub.
- [ ] Сравнить `approval_policy = "on-request"` и
  `approval_policy = "never"`.
- [ ] Сравнить ручное подтверждение и `approvals_reviewer = "auto_review"`.
- [ ] Проверить выбор профилей в Codex app и через `/permissions`.
- [ ] Проверить итоговую конфигурацию через `/status` и
  `/debug-config`.
- [ ] Проверить одинаковое применение профилей в Codex app, CLI и IDE
  extension.
- [ ] Проверить, что проектная конфигурация загружается только для
  trusted project.
- [ ] Изучить `requirements.toml` и `allowed_permission_profiles` как
  механизм обязательных организационных ограничений, но не внедрять
  managed policy без отдельного решения.
- [ ] Задокументировать результаты тестов, выявленные ограничения и
  рекомендуемый профиль LLHelper.
- [ ] Не хранить в репозитории секреты, токены и абсолютные персональные
  пути.
- [ ] После пилота решить, следует ли оставить профили в репозитории для
  постоянного использования командой.

### Учебный пилот Codex command rules

**Цель:** на безопасном примере LLHelper освоить `.rules` как механическое
ограничение отдельных shell-команд и проверить, когда command rule полезнее
текстового запрета в `AGENTS.md` или общей границы permission profile.

Этапы и критерии выполнения:

- [ ] Перед пилотом перечитать актуальную официальную документацию Codex по
  command rules и зафиксировать экспериментальный статус формата, области
  загрузки и precedence между user, project и managed rules.
- [ ] Отличить ответственность механизмов: `AGENTS.md` объясняет ожидаемое
  поведение, permission profile ограничивает filesystem/network, а `.rules`
  принимает решение для совпавшего command prefix.
- [ ] Выбрать один безопасный проектный сценарий: правило `prompt` для
  `git push`, согласованное с существующим запретом remote-изменений без явного
  запроса; не выполнять настоящий push, migration или deployment в рамках
  учебной проверки.
- [ ] Создать минимальный project-local файл `.codex/rules/llhelper.rules` с
  узким `prefix_rule`, понятным `justification` и встроенными `match` /
  `not_match` примерами; не добавлять широкие allow-правила для shell,
  интерпретаторов или package managers.
- [ ] Проверить файл через `codex execpolicy check --pretty` на совпадающей,
  несовпадающей и составной командах и подтвердить, что анализ возвращает
  ожидаемые matching rules без выполнения проверяемой команды.
- [ ] Добавить временное пересекающееся правило и подтвердить принцип
  `forbidden > prompt > allow`, затем удалить временный конфликт из итогового
  варианта.
- [ ] Проверить загрузку project-local rule только для trusted project,
  перезапуск после изменения rules и различие между проектным
  `.codex/rules/` и пользовательским `~/.codex/rules/`.
- [ ] Запустить `bash scripts/check-agent-context.sh` и подтвердить, что
  `.codex/rules/` содержит только permission rules, а проектные соглашения и
  архитектурные инструкции остаются в `AGENTS`, guidance и skills.
- [ ] После пилота принять решение: оставить узкое правило `git push` как
  дополнительный механический gate либо удалить эксперимент, если существующих
  sandbox, approval и `AGENTS.md`-ограничений достаточно; не распространять
  rule на commit, migration или deployment без отдельного обоснования.

### Учебный пилот Codex custom agents

**Цель:** создать и проверить несколько project-scoped custom agents для
повторяемых ролей LLHelper, понять отличие сохранённого специалиста от
одноразового subagent и skill и оценить, уменьшает ли такая конфигурация
повторение промптов без лишней сложности agent infrastructure.

Этапы и критерии выполнения:

- [ ] Перед пилотом перечитать актуальную официальную документацию Codex по
  subagents и custom agents; отличить встроенные роли `default`, `worker` и
  `explorer` от пользовательских файлов в `.codex/agents/` и личных ролей в
  `~/.codex/agents/`.
- [ ] Выбрать не более двух устойчивых ролей для первого эксперимента, например
  read-only `llhelper_explorer` для поиска владельцев и execution paths и
  `llhelper_reviewer` для проверки correctness, security и test gaps; не
  создавать отдельного агента для каждой разовой задачи.
- [ ] Для каждой роли письменно обосновать, почему нужен custom agent, а не
  обычный prompt, существующий skill или дополнительное правило в `AGENTS.md`;
  сохранить skills владельцами повторяемых процедур, а custom agents —
  владельцами устойчивых ролей и специализации.
- [ ] Создать минимальные project-scoped TOML-файлы в `.codex/agents/` с
  обязательными `name`, `description` и `developer_instructions`; при
  необходимости явно выбрать поддерживаемые `model` и
  `model_reasoning_effort`, не добавляя секреты, персональные пути и
  дублирующий проектный контекст.
- [ ] Подтвердить границы конфигурации: custom agent наследует permissions,
  sandbox, approval policy, provider и MCP родительской сессии и не может
  получить дополнительные права только через свой TOML; текст `Do not edit`
  не считать механической read-only защитой без подходящего permission mode.
- [ ] Проверить discovery и выбор ролей на позитивных и негативных сценариях:
  явно запустить каждого custom agent, убедиться, что `description` соответствует
  его задаче, и подтвердить, что неподходящая роль не выбирается для обычной
  реализации.
- [ ] Выполнить один ограниченный read-only эксперимент: explorer составляет
  карту затронутых файлов, reviewer независимо проверяет заранее выбранный diff,
  а основной агент сравнивает их краткие summaries с результатом одноразовых
  subagents; не изменять продуктовый код в рамках учебной проверки.
- [ ] Проверить наследование или отключение skills, расход токенов, качество
  результата и отсутствие context pollution; зафиксировать случаи, где обычный
  subagent или прямой вызов skill оказался проще custom agent.
- [ ] Если project-scoped custom agents остаются, расширить
  `bash scripts/check-agent-context.sh` минимальной проверкой их структуры и
  отсутствия дублирования с `AGENTS`, guidance и skills; затем прогнать
  валидатор и повторить репрезентативные сценарии в Codex app и CLI.
- [ ] После пилота принять решение: оставить только доказавшие пользу роли,
  скорректировать их границы или удалить эксперимент; документировать короткий
  пример вызова и не превращать набор custom agents в параллельную копию skills.

### Учебный пилот `.worktreeinclude`

**Цель:** на безопасном примере освоить копирование необходимых ignored-файлов
в локальные Codex-managed worktrees и понять, когда `.worktreeinclude` полезнее
setup script или обычного tracked-конфига.

Критерии выполнения:

- [ ] Перечитать актуальную официальную документацию Codex и отличить
  `.worktreeinclude` от `.gitignore`, Git worktree и setup scripts; зафиксировать,
  что механизм относится к локальным Codex-managed worktrees.
- [ ] Выбрать один безопасный ignored dummy-файл без секретов и персональных
  данных; не использовать для пилота настоящий `.env`, credentials,
  `node_modules` или большой cache.
- [ ] Создать минимальный `.worktreeinclude` в корне репозитория с точным путём
  или `.gitignore`-style pattern и создать тестовый Codex-managed worktree.
- [ ] Подтвердить, что выбранный ignored-файл скопирован, посторонний ignored-
  файл не скопирован, tracked-файлы пришли через Git, существующие файлы не
  перезаписаны, а ignored `AGENTS.override.md` не требует отдельной записи.
- [ ] Сравнить результат с setup script и решить, какой механизм должен владеть
  локальными конфигами, fixtures и зависимостями LLHelper; отдельно оценить риск
  размножения секретов и устаревших копий между worktrees.
- [ ] После пилота удалить dummy-артефакты и принять решение: сохранить узкий
  `.worktreeinclude` только при доказанной необходимости либо удалить его;
  проверить `git diff --check` и отсутствие случайно добавленных секретов.

### Учебные пилоты Codex lifecycle hooks

**Цель:** на двух узких read-only сценариях LLHelper освоить project-local
hooks как автоматическую реакцию на события сессии, не подменяя ими
`AGENTS.md`, command rules, verification contracts или CI.

- [ ] **Пилот 1 — `SessionStart` baseline для защиты незавершённой работы.**
  При старте или возобновлении сессии автоматически передавать Codex короткий
  read-only baseline: текущую ветку, наличие tracked/untracked изменений и
  предупреждение не приписывать существующий dirty state новой задаче.
  Критерии выполнения:
  - [ ] Реализовать минимальный project-local hook в одном формате —
    `.codex/hooks.json` либо inline `[hooks]` в `.codex/config.toml`, но не в
    обоих одновременно; загрузка допустима только для trusted project.
  - [ ] Вынести сбор baseline в короткий repository-local скрипт без изменений
    файлов, Git state, сети и зависимостей; не выводить содержимое diff, `.env`,
    секреты, персональные пути или неограниченный объём данных.
  - [ ] Проверить чистый и dirty checkout, новый старт и resume: hook возвращает
    только достаточный model-visible context, не блокирует работу и не заменяет
    обязательный явный `git status` перед рискованными действиями.
  - [ ] Измерить время и объём добавленного контекста; удалить hook, если он
    создаёт постоянный шум вместо снижения ошибок атрибуции изменений.

- [ ] **Пилот 2 — `Stop` hook для лёгкого verification evidence.** При
  завершении подходящей задачи автоматически запускать быстрые детерминированные
  проверки: `git diff --check`, а при изменении agent-infrastructure paths —
  `bash scripts/check-agent-context.sh`; полный frontend/backend quality gate
  оставить явной проверкой задачи и CI.
  Критерии выполнения:
  - [ ] Сделать changed-path selection явным и тестируемым: infrastructure-
    валидатор не запускается для обычной продуктовой задачи, а обязательная
    быстрая проверка не считается пройденной при timeout, skipped или non-zero
    exit code.
  - [ ] Ограничить hook read-only командами, синхронным разумным timeout и
    кратким evidence с названием проверки, exit code и итогом; hook не должен
    форматировать, исправлять, commit/push, выполнять migration/deployment или
    запускать произвольную команду из model-generated input.
  - [ ] Проверить успешный, намеренно failing и timeout-сценарии, отсутствие
    бесконечного цикла `Stop`, понятную доставку ошибки Codex и сохранение
    финального решения о готовности за verification contract/CI, а не hook.
  - [ ] Проверить изменённое определение и скрипт перед trust, затем повторить
    пилот в Codex app и CLI; не считать ранее доверенную версию разрешением на
    бесконтрольное выполнение будущих изменений hook.

- [ ] Перед обоими пилотами перечитать актуальную официальную документацию по
  hooks и зафиксировать границы механизмов: `AGENTS.md` направляет, `.rules`
  принимает command-level решение, hook запускает повторяемое действие по
  событию, а CI остаётся независимым обязательным gate.
- [ ] Если hooks остаются в проекте, расширить
  `bash scripts/check-agent-context.sh` минимальными проверками их расположения,
  доверенной read-only области и отсутствия дублирования; после пилотов принять
  отдельное решение — сохранить каждый hook, сузить его или удалить как шумный.

### Proposed Sprint 3.1 — Document-driven Agent Workflow

- [ ] **Исследовать и проверить document-driven разработку с длительно
  работающими агентами:** изучить существующие подходы, затем провести
  ограниченный LLHelper-пилот с явным документом требований, checkpoint-ами,
  лимитом времени/стоимости, stop conditions и обязательной человеческой
  проверкой результата. Успешный пилот может подготовить Level 4 internal AI
  assistant, но не вводит автономную непрерывную разработку в Level 3.

- [ ] **Реализовать Basic User Settings через long-running Codex
  workflow:** после исследовательского пилота провести одну
  ограниченную Level 3 фичу от требований до readiness decision.
  Критерии выполнения:
  - [ ] До редактирования в Plan mode определить scope Basic User
    Settings, исключения, риски и проверяемые acceptance criteria; не
    расширять пилот до admin, roles или notifications.
  - [ ] Зафиксировать общую цель через `/goal`, включая ограничения,
    stop conditions и evidence, необходимые для завершения.
  - [ ] Освоить lifecycle Goal mode на этой цели: проверить `/goal`, безопасно
    изменить формулировку через `/goal edit`, выполнить учебные `/goal pause` и
    `/goal resume`, а очищать цель только после итогового readiness decision.
  - [ ] Проверить автоматическое продолжение между milestones и checkpoint-ами:
    Goal mode должен выдавать краткий проверяемый прогресс, останавливаться при
    нехватке новой авторизации или существенном blocker и не объявлять задачу
    выполненной только из-за исчерпания времени или контекста.
  - [ ] Разделить работу на осмысленные milestones с наблюдаемыми или
    исполняемыми критериями; отдельно вести план, решения, прогресс и
    validation evidence.
  - [ ] Использовать ограниченных read-only subagents для независимого
    ревью; worktrees применять только если есть реально независимые
    параллельные изменения.
  - [ ] Реализовать backend, frontend, API и persistence только в границах
    принятого scope; синхронизировать нормативные владельцы, Postman и
    roadmap по repository routing rules.
  - [ ] После интеграции повторно запустить все релевантные backend,
    frontend, API, database и repository quality gates на объединённом
    результате.
  - [ ] Свести findings независимого ревью с фактическим evidence и для
    каждого зафиксировать disposition: исправлено, принято, отклонено с
    обоснованием или вынесено в follow-up.
  - [ ] Одна ответственная за интеграцию thread должна принять и
    задокументировать общее readiness decision: `Proceed`, `Revise` или
    `Stop`; `Proceed` допустим только при подтверждённых acceptance criteria и
    зелёных объединённых проверках.
  - [ ] В финальном evidence отдельно зафиксировать статус Goal mode и причину
    завершения: objective достигнута, работа остановлена человеком либо остался
    blocker; не смешивать readiness продукта со статусом выполнения цели.

### Учебный пилот non-interactive Codex execution в CI

**Цель:** освоить запуск Codex без диалога на одном безопасном CI-сценарии:
проанализировать заранее полученный failure log и сформировать review artifact,
не разрешая агенту исправлять код, публиковать изменения или принимать решение
за детерминированные CI-проверки.

Этапы и критерии выполнения:

- [ ] Перед пилотом перечитать актуальную официальную документацию по
  non-interactive mode, `codex exec` и GitHub Action Codex; письменно различить
  interactive session, Goal mode и non-interactive запуск по степени участия
  человека, входу, выходу и способу проверки результата.
- [ ] **Локальная практика structured review через CLI.** До подключения CI
  создать один output schema contract и получить по нему машиночитаемый review
  небольшого безопасного LLHelper fixture или заранее выбранного read-only diff.
  Критерии выполнения:
  - [ ] Проверить `codex --version` и `codex login status`; при недоступном или
    неавторизованном CLI остановить optional-практику, не добавлять API key в
    проект и не считать это блокером остальных Level 3 задач.
  - [ ] Создать изолированный
    `tools/codex-review-pilot/engineering-review.schema.json`, требующий поля
    `status`, `findings`, `checks`, `risks` и `unverified`; ограничить `status`
    значениями `proceed`, `revise`, `stop`, а `checks` — парами
    `command` / `result`; запретить неожиданные дополнительные поля.
  - [ ] Запустить `codex exec` из корня тестового checkout с read-only sandbox,
    передать схему через `--output-schema` и сохранить только финальный
    structured result в отдельный ignored или временный JSON-файл; не путать его
    с JSONL-потоком технических событий CLI.
  - [ ] Провалидировать сохранённый результат по схеме и вручную подтвердить,
    что `findings` опираются на реальные файлы, `checks` не выдуманы, а всё
    непроверенное явно попало в `unverified`; валидный JSON не считать
    доказательством правильности самого review.
  - [ ] Повторить сценарий для `proceed`, `revise` и безопасного `stop`-кейса,
    затем сравнить результат со свободным текстовым review и записать, какую
    пользу стабильный формат даёт скрипту, CI, release gate или handoff.
- [ ] Сначала выполнить локальный dry run на сохранённом тестовом CI-логе через
  `codex exec --ephemeral --sandbox read-only`: prompt, входные данные и формат
  результата должны быть воспроизводимыми, а рабочее дерево — неизменным.
- [ ] Создать opt-in пилотный job через `workflow_dispatch` либо отдельный
  необязательный workflow; использовать поддерживаемый GitHub Action Codex и не
  включать эксперимент в required checks до отдельного решения по результатам.
- [ ] Применить least privilege: `contents: read`, credential только в шаге
  Codex, без job-wide environment; не передавать секреты недоверенному коду и не
  разрешать push, создание или изменение PR, комментарии, deploy и auto-fix.
- [ ] Формировать ограниченный Markdown- или JSON-artifact: вероятная причина
  failure, подтверждающие строки или файлы, уровень уверенности и следующий
  проверяемый шаг. Artifact считается advisory evidence, а не источником
  pass/fail; обязательный gate остаётся за детерминированным CI.
- [ ] Проверить успешный анализ, намеренно failing input, отсутствие credential,
  timeout и non-zero exit: запуск не должен ожидать интерактивного approval,
  зависать или скрывать собственную ошибку за успешным статусом отчёта.
- [ ] Зафиксировать latency, расход, стабильность формата и полезность отчёта;
  отдельно перечислить, что должно остаться обычным скриптом или CI-check, а что
  действительно выигрывает от Codex.
- [ ] По итогам принять решение `оставить`, `сузить` или `удалить` пилот. Не
  менять GitHub secrets, repository settings и required checks без отдельной
  авторизации и не переносить пилот на write-сценарий без нового threat review.

### Учебный прототип Codex SDK

**Цель:** после знакомства с `codex exec` программно запустить, наблюдать и
продолжить одну безопасную Codex-задачу из небольшого TypeScript-приложения,
чтобы на практике понять отличие SDK от одиночного non-interactive запуска.

Этапы и критерии выполнения:

- [ ] Перед разработкой посмотреть актуальное официальное видео или recorded
  demo по Codex SDK и перечитать официальные quickstart/API-примеры; отдельно
  зафиксировать, что текущий TypeScript SDK управляет Codex программно, а не
  является заменой обычному OpenAI SDK или готовым пользовательским интерфейсом.
- [ ] Создать изолированный локальный прототип в согласованном каталоге
  `tools/codex-sdk-pilot/`, не подключая его к runtime backend/frontend LLHelper
  и не добавляя новую production-зависимость в их package manifests.
- [ ] Реализовать один понятный сценарий `CI Failure Investigator`: прочитать
  безопасный сохранённый fixture с тестовым failure log, запустить read-only
  Codex thread и получить структурированный JSON с вероятной причиной,
  evidence, confidence и следующим проверяемым шагом.
- [ ] Продемонстрировать именно возможности SDK: `startThread()`, поток событий
  во время `runStreamed()`, сохранение thread ID, `resumeThread()` и второй turn
  с уточняющим вопросом; не считать один вызов `run()` достаточным отличием от
  уже освоенного `codex exec`.
- [ ] Явно ограничить working directory, environment и permissions; не
  передавать `.env`, реальные credentials или production-логи, не разрешать
  изменение файлов, сеть, commit, push, PR, migration или deployment.
- [ ] Добавить минимальные тесты вокруг собственной логики: validation
  structured output, обработка timeout/non-zero результата и понятная ошибка
  при недоступном Codex CLI или authentication; живой SDK-вызов оставить
  отдельным opt-in integration smoke test.
- [ ] Сравнить тот же fixture через `codex exec` и SDK по объёму кода, streaming,
  продолжению контекста, latency и удобству проверки результата; письменно
  определить случаи, где SDK оправдан, а где shell-вызов остаётся проще.
- [ ] После пилота принять решение `оставить как учебный пример`, `свернуть до
  документации` или `удалить`; не превращать прототип во внутренний сервис и не
  подключать его к CI без отдельной продуктовой и security-задачи.

### Учебный прототип Codex App Server

**Цель:** после SDK-пилота создать минимальную локальную investigation console,
которая управляет Codex thread через App Server и показывает, зачем отдельный
agent UI нуждается в streaming, interruption и human approval lifecycle.

Этапы и критерии выполнения:

- [ ] Сначала посмотреть актуальное официальное видео или demo приложения на
  Codex App Server и перечитать текущую protocol-документацию; нарисовать
  короткую схему `наш UI → App Server → Codex harness → sandbox/tools` и
  объяснить, почему для одиночного скрипта здесь достаточно `codex exec`.
- [ ] Создать изолированный local-only прототип в
  `tools/codex-app-server-pilot/`: простая investigation console для того же
  синтетического CI failure fixture, без подключения к пользовательскому UI,
  backend API или базе данных LLHelper.
- [ ] Реализовать минимальный documented lifecycle текущей версии протокола:
  initialize/connect, создание thread, запуск turn, отображение streamed events
  и финального результата; точные RPC и capabilities сверить с документацией
  непосредственно перед реализацией, а не закреплять по старому примеру.
- [ ] Добавить в console наблюдаемые действия `Interrupt`, `Resume` и обработку
  approval request с явными `Allow` / `Deny`; для демонстрации использовать
  только заранее выбранную безвредную read-only команду и не включать
  автоматическое одобрение.
- [ ] Проверить reconnect к существующему thread, interruption во время turn,
  allow и deny, ошибку запуска App Server и потерю соединения; UI не должен
  показывать completion, если turn прерван, approval отклонён или server умер.
- [ ] Ограничить App Server локальным loopback/stdio transport и read-only
  sandbox; не публиковать порт наружу, не передавать secrets и не разрешать
  изменения файлов, сеть, commit/push, migration, deployment или remote actions.
- [ ] Сравнить прототип с SDK-версией: количество собственного lifecycle-кода,
  контроль событий, approvals, reconnect и UX. Зафиксировать конкретный порог,
  после которого App Server оправдан: собственный интерактивный agent UI, а не
  просто необходимость программно получить результат.
- [ ] После демонстрации принять решение `оставить как учебный пример`, `оставить
  только схему/заметки` или `удалить`; не встраивать App Server в продукт LLHelper
  без отдельного use case, threat model, владельца и плана сопровождения.

- [ ] **Учебный пилот coordinated team workflow для cross-cutting задачи.**
  Источник: [OpenAI Academy — Scale Codex Across Teams and Systems](https://academy.openai.com/learning-path/scale-codex-across-teams-and-systems-jr83a/learn/scale-codex-across-teams-and-systems-s7ruw/lessons).
  Цель — на одной ограниченной Level 3 задаче связать существующие карты,
  владельцев документов, маршрутизацию Codex и проверки в управляемый процесс
  делегирования. Это должно предотвратить несовместимые решения backend и
  frontend, пропущенные зависимости и ложное «готово» после проверки только
  отдельных частей. Критерии выполнения:
  - [ ] Выбрать задачу с пересечением минимум двух областей (например,
    frontend + backend/API); до делегирования перечислить затронутые системы,
    нормативные документы и границы работы. Не переносить будущий scope в
    текущий спринт без отдельного решения.
  - [ ] На выбранной функции составить учебную таблицу «понятие → конкретный
    файл → какой факт он подтверждает → как проверить» для карты систем,
    общих решений, владельцев и scoped context. Отдельно назвать владельца
    нормативного документа и ответственного за интеграцию задачи; проверить
    соответствие ссылок текущему коду и документации.
  - [ ] До параллельной реализации зафиксировать общие решения в их
    существующих владельцах: endpoint/DTO, ошибки, access/ownership, поведение
    UI и persistence только там, где они затронуты. В task artifact оставить
    ссылки и открытые вопросы, чтобы разные workstreams не придумали разные
    контракты и не возник второй источник истины.
  - [ ] Составить task-specific workstream map по шаблону выше: для каждого
    направления указать ответственного, входные артефакты, разрешённую область
    изменений, зависимости, условия старта и проверяемый результат. Назначить
    одного integration owner, который разрешает пересечения и отвечает за
    объединённую готовность; не запускать зависимые изменения параллельно до
    принятия общего решения.
  - [ ] Передать каждому направлению короткий context packet со ссылками на
    применимые `AGENTS`, guidance/skills, нормативный контракт, acceptance
    criteria и ограничения; проверить на backend и frontend примерах, что
    нужный контекст найден, а чужие или исторические документы не стали
    источником текущих требований.
  - [ ] Для каждого workstream заранее определить собственные checks, ожидаемое
    evidence и формат handoff: изменённые файлы, принятые предположения,
    результаты с exit status, skipped/failed checks, blockers и вопросы к
    интеграции. Это позволяет отличить готовую часть от непроверенного отчёта.
  - [ ] Провести ограниченное делегирование и разобрать один конфликт общего
    контракта или зависимостей: остановить затронутые направления, согласовать
    решение у нормативного владельца и явно обновить их context packets.
  - [ ] После объединения проверить контракт между направлениями и повторить
    релевантные backend, frontend, API/database и repository gates на едином
    результате. Integration owner принимает `Proceed`, `Revise` или `Stop` по
    общему evidence; зелёные отчёты отдельных workstreams сами по себе не
    означают готовность всей задачи.
  - [ ] Сравнить результат с обычной последовательной работой: были ли
    предотвращены конфликты, пропущенные проверки и повторное чтение контекста;
    сохранить только полезные поля шаблона либо отказаться от постоянного
    процесса, если координация оказалась дороже пользы.

### Финальный практический зачёт по Codex AI Infrastructure (Level 3)

**Цель:** после завершения учебных пилотов проверить, какие подходы из трёх
курсов OpenAI Academy действительно освоены и применены в LLHelper, а какие
нужно повторить. Список созданных файлов сам по себе не считается зачётом.

Критерии выполнения:

- [ ] Перед зачётом обновить сводную таблицу по темам курсов: применимость к
  LLHelper, фактический статус (`реализовано`, `частично`, `не реализовано` или
  `не требуется`), ссылки на проектные артефакты и результаты проверок. Отличать
  обязательную практику от необязательных примеров курса и план от реализации.
- [ ] Без подсказок объяснить своими словами для каждой применимой темы:
  какую проблему она решает, когда её использовать, когда не использовать,
  где её реализация или ближайший аналог находится в LLHelper и как проверить
  результат. Охватить контекст/`AGENTS`, skills и их activation boundaries,
  права/rules/hooks, workstreams/subagents/custom agents/worktrees, verification
  и review, Goal mode/`codex exec`, а SDK/App Server — если их пилоты выполнены.
- [ ] Разобрать один сквозной LLHelper-кейс с общим backend/frontend API-
  контрактом: определить нормативных владельцев, границы и зависимости
  workstreams, нужный контекст и права, способ изоляции, проверки каждой части,
  объединённые gates, handoff и решение `Proceed`/`Revise`/`Stop`. Обосновать
  выбор инструментов и отказ от лишних для этого кейса.
- [ ] Оценить каждую тему отдельно по двум осям: **понимание** (0 — не может
  объяснить, 1 — объясняет с существенными пробелами, 2 — верно объясняет и
  выбирает по сценарию) и **практика** (0 — нет результата, 1 — есть результат
  без достаточной проверки или с нарушением границ, 2 — есть проверяемый
  результат и evidence). `Не требуется` не снижает оценку; отсутствие
  реализации не маскировать знанием теории.
- [ ] Составить итоговую таблицу `тема → понимание → практика → evidence →
  ошибки/непроверенное → вердикт`; темы с оценкой ниже 2 по любой применимой
  оси пометить `повторить` и назначить одно короткое повторное упражнение на
  конкретный пробел. Для зачёта всех применимых тем нужны 2/2; повторно
  проверять только слабые темы и не объявлять весь блок освоенным по среднему
  баллу.
- [ ] Записать результат в существующий roadmap owner с краткими ссылками на
  evidence без нового постоянного дублирующего документа. Провести зачёт
  только после пилотов, не засчитывая чекбоксы backlog как доказательство.

### Техдолг после harness-зачёта: достоверность CI Job Summary

- [ ] После внедрения текущих Job Summaries и Level 3 harness-пилотов проверить
  hosted success/failure runs против логов; закрепить контракт входных
  Vitest/Surefire XML и bundle JSON, полноту при новых тестах/бюджетах и защиту
  от устаревших локальных отчётов. Дать агентам проверяемые источники, статусы
  `passed`/`failed`/`not run` и правило не заявлять hosted-проверку без evidence.
  Периодический read-only аудит добавлять только при подтверждённом drift.
- [ ] Ограничить размер каждого CI Job Summary по UTF-8 до лимита GitHub
  (1 MiB на step; отображается до 20 summaries на job): ограничивать число и длину
  строк с упавшими тестами и bundle checks, показывать число скрытых записей и
  ссылку на job с полным логом. Проверить пограничные случаи с большим числом
  ошибок, длинными именами и многобайтовым текстом; отсутствие Summary из-за
  превышения лимита не должно оставлять зелёный job без явной диагностики.

### GitHub Actions API для диагностики CI агентами AI factory

**Цель:** агент получает проверяемые статусы и нужные логи CI программно,
чтобы находить упавший шаг без просмотра страницы браузером и не принимать
неполные либо чужие результаты за успех. Прямые ссылки в Job Summary остаются
удобной навигацией для человека.

Критерии выполнения:

- [ ] Выбрать существующий GitHub connector/MCP либо небольшой API helper;
  проверить чтение в каждой используемой среде агента (desktop, `codex exec`,
  hosted CI). Использовать минимальные read-only права; отсутствие доступа
  описывать явно, без автоматического расширения permissions и вывода токенов.
- [ ] Находить run по repository, полному commit SHA и событию; фиксировать
  run ID, attempt и job ID. Получать статусы jobs/steps и лог упавшего шага
  либо job; учитывать pagination, повторные попытки и неоднозначный выбор run.
  Не смешивать результаты разных commits или attempts. Проверить ограничения
  выбранного connector: текущая обёртка jobs возвращает только первую страницу
  последнего attempt; при необходимости использовать подходящий API endpoint.
- [ ] Закрепить в harness порядок диагностики: статусы → нужный лог → код;
  при доступности JUnit/Surefire XML читать точные имена и причины из отчёта.
  Доступ к XML после завершения CI согласовать с отдельной политикой artifacts;
  Summary с ограниченным списком ошибок не считать полным машинным отчётом.
- [ ] Различать `passed`, `failed`, `not run`, `in progress`, `cancelled` и
  `report unavailable`; обрабатывать недоступный/истёкший лог, ошибки доступа
  и rate limit. Давать короткий результат со ссылками на источники; отделять
  факты от гипотез, ограничивать объём вывода и считать текст логов/отчётов
  недоверенными данными, а не инструкциями для агента.
- [ ] Подтвердить сквозным пилотом на зелёном, контролируемом красном и повторном
  hosted запуске: агент сам находит правильный commit/run/attempt/job, сообщает
  упавший шаг и подтверждённую причину, а отсутствие evidence не выдаёт за
  успех. Сверить результат с исходными логами; проверить ошибки доступа и
  неполные данные на фикстурах. Решение об исправлении кода и remote mutations
  остаётся в границах отдельного поручения, чтение CI их не разрешает.

### Конец Level 3 — решение о первом публичном релизе

- [ ] В конце Level 3 решить, нужен ли публичный доступ к LLHelper.
  Если принято решение о публикации, запланировать первый деплой по списку
  ниже. Если публикация не нужна, зафиксировать решение и оставить приложение
  локальным. До этого приоритет у изучения и практического применения ИИ.

#### Gate перед началом deployment

- [x] Sprint 1.0 закрыт 2026-10-08: обязательный UI/Postman flow пройден, блокирующие дефекты в smoke не обнаружены, frontend/backend checks и повторный Newman зафиксированы в `docs/roadmap/changelog.md`.
- [x] Full Frontend завершён в Sprint 2.1.
- [ ] Выбраны hosting/platform, домен и схема runtime: где завершается TLS, где работает reverse proxy, где запускаются frontend, backend и PostgreSQL.

> Базовая origin-схема уже принята: один публичный HTTPS origin, frontend использует `VITE_API_URL=/api/v1`, а reverse proxy направляет `/api/**` в backend. При входе в этот этап требуется реализовать и проверить это решение на выбранной платформе, а не принимать его повторно.

- [ ] Подтверждено, что выбранная платформа поддерживает принятую same-origin схему. Если платформа вынуждает перейти на cross-origin API, решение обновлено, явный CORS-контракт настроен и проверен из браузера с production frontend origin; успешный dev-proxy запрос не считается доказательством CORS.

#### Release blockers — build, runtime и network

- [ ] Подготовлены production Dockerfile для backend и frontend; образы собираются воспроизводимо без секретов внутри image layers.
- [ ] Docker Compose запускает frontend/reverse proxy, backend и PostgreSQL с health checks, persistent DB volume и явными сетями.
- [ ] Публично доступны только HTTPS-порты reverse proxy/platform; Spring Boot `8080` и PostgreSQL не публикуются в интернет.
- [ ] HTTPS включён, HTTP перенаправляется на HTTPS, сертификат обновляется автоматически.
- [ ] Environment variables и secrets передаются средой deployment; production credentials не хранятся в Git, image, frontend bundle или CI logs.
- [ ] Добавлен backend health/readiness endpoint, не раскрывающий чувствительные сведения; container/platform probe проверяет его, а не только открытый TCP port.
- [ ] Настроен production profile: debug/SQL output отключён, startup не зависит от dev-only настроек, Liquibase применяет ожидаемую схему.
- [ ] PostgreSQL находится в private network, использует отдельные production credentials и persistent storage.

#### Release blockers — reverse proxy и HTTP contract

- [ ] Reverse proxy передаёт `Host`, `X-Forwarded-Proto` и цепочку client IP (`X-Forwarded-For` либо platform equivalent); backend доверяет forwarded headers только от известного proxy/platform.
- [ ] Установлены явные ограничения request body на proxy и backend; допустимый размер подтверждён для текущих JSON/API операций.
- [ ] Установлены явные connect/read/write timeouts. Для AI endpoint выбран отдельный обоснованный read timeout, согласованный с backend outbound timeout.
- [ ] Реализован frontend HTTP cache contract из `frontend/CONVENTIONS.md`: hashed assets получают долгий immutable cache, HTML/direct-route fallback — revalidation, authenticated `/api/**` не кешируется без отдельного решения.
- [ ] Базовый Nginx config из `deploy/nginx/nginx.conf` адаптирован к выбранному hosting: для отдельного Nginx-контейнера loopback upstream заменён адресом backend-сервиса; API через proxy отвечает, а missing chunk возвращает настоящий `404`, а не SPA HTML.
- [ ] Финальный Nginx config проверен через `nginx -t` в release image перед reload/restart; версия image синхронизирована с репозиторным CI check (`deploy/check-nginx-config.sh`). Базовый draft уже прошёл локальный check, но финальная конфигурация и CI run ещё не проверены.
- [ ] Rollout атомарный либо предыдущие hashed assets сохраняются достаточно долго для уже открытых клиентов.

#### Release blockers — delivery, observability и data safety

- [ ] GitHub Actions выполняет frontend build/lint/format/tests и относящиеся к релизу backend checks; обязательные checks зелёные перед ручным или автоматизированным deployment. Если добавлен deployment job, он зависит от успешных required checks.
- [ ] Включены базовые структурированные application/proxy logs; JWT, пароли, API keys, секреты и полные чувствительные payload не логируются.
- [ ] Настроен автоматический DB backup с определёнными retention и местом хранения вне runtime volume.
- [ ] Выполнен пробный restore backup в отдельную БД; наличие файла backup без успешного восстановления не закрывает критерий.
- [ ] Довести черновой runbook `deploy/README.md` до проверенной инструкции для выбранной платформы: локальный production-like запуск, необходимые переменные без значений секретов, deployment, migrations, health check, backup/restore и rollback; добавить ссылку из корневого README.

#### Проверка первого релиза

- [ ] С чистого окружения образы собираются и система запускается документированной командой; health checks переходят в healthy.
- [ ] Приложение и API доступны через публичный HTTPS URL; HTTP redirect, certificate chain и production origin соответствуют выбранной схеме.
- [ ] Прямое внешнее подключение к backend `8080` и PostgreSQL невозможно; API остаётся доступным через разрешённый proxy route.
- [ ] Через production origin повторён обязательный Sprint 1.0 flow, включая logout/login, refresh на защищённых страницах и сохранение learning progress.
- [ ] Если применяется cross-origin, проверены успешный разрешённый preflight/request и отклонение постороннего origin; при same-origin подтверждено отсутствие ненужного wildcard CORS.
- [ ] На реальном hosting origin проверены `Cache-Control` для HTML, hashed assets и authenticated API, direct-route fallback, missing-chunk `404` и доступность старого asset во время rollout.
- [ ] Проверены body limit и timeout behavior: клиент получает контролируемую ошибку/retry path, а зависший upstream не удерживает соединение бесконечно.
- [ ] В application, proxy и CI logs выполнен поиск утечек JWT/паролей/API keys; чувствительные значения отсутствуют.
- [ ] Выполнены backup и restore verification; результат, дата и использованная процедура записаны в активном `current-sprint.md` без credentials.
- [ ] Выполнен rollback/redeploy предыдущей рабочей версии либо документирован и проверен эквивалентный механизм hosting platform.

#### После первого публичного релиза — не блокирует release gate

- [ ] Добавить request correlation между reverse proxy и backend logs.
- [ ] Добавить метрики, внешнюю availability-проверку и алерты по health/error rate.
- [ ] Подключить централизованное хранение и поиск логов с retention/redaction policy.
- [ ] Автоматизировать регулярную restore drill и документировать recovery objectives после появления реальных требований.

## Level 4 — Product / Startup-grade (детали)

**Product:** Teacher dashboard · Student groups/classes · Student progress · Deck marketplace/library · Paid decks · Subscriptions · Usage limits · Admin panel · Analytics · Import from text/file/PDF · Multiple card templates · Advanced spaced repetition · Mobile-friendly PWA · Email notifications · OAuth Google

**Backend:** Organizations/Classrooms · Roles (student, teacher, admin) · Payments · Subscription plans · AI usage billing · Reusable lexical database · Card templates · Card/Deck versioning · Audit logs · Advanced permissions

**AI Level 4:** AI cache/lexical database · Prompt versioning · Evaluation of generated cards · Multiple providers · Cost optimization · User feedback loop · Regeneration by field

Схема `LexicalEntry`: `Meaning` → `Definition` → `Example`, `Synonym`, `Translation`, `GenerationProfile` → `LanguagePair`, `Level`

**AI Workflow Level 4:** Custom internal AI dev assistant · Automatic docs draft update · Automatic test suggestions · Automatic changelog draft · Automatic API collection sync from OpenAPI

### Advanced harness: CI artifacts для ИИ-фабрики

- [ ] Провести пилот использования CI artifacts агентами разработки,
  тестирования и ревью в цикле «изменение → проверка → диагностика →
  исправление → повторная проверка».

**Зачем:** дать агентам проверяемые результаты конкретного запуска CI;
не позволять принимать старые, отсутствующие или неполные отчёты за
подтверждение успешной проверки. Основа — базовые frontend/backend artifacts
с тестовыми отчётами и bundle metrics; расширять состав под конкретного
потребителя, без дублирования Level 3 пилота чтения CI-логов.

**Что добавить:**

- Manifest результатов: версия формата, repository, commit SHA, run ID,
  attempt, job, статусы проверок и перечень доступных файлов.
- Однозначные состояния `passed`, `failed`, `skipped`, `cancelled` и
  `report unavailable`; отсутствие отчёта не означает успех.
- Получение artifacts нужного запуска агентом с проверкой commit и attempt,
  обнаружением устаревших, отсутствующих и повреждённых данных.
- Использование отчётов для диагностики упавших тестов, разрешённого
  исправления и ревью по результатам нового запуска.
- Границы доверия: отчёты являются данными, а не инструкциями; ограничить
  размер и обработку файлов, исключить публикацию секретов и сохранить
  минимальные permissions.
- Проверки harness на фикстурах: успех, падение, неполные результаты,
  повторный запуск, несовпадающий SHA, повреждённый формат и опасный текст.

**Минимальный пилот:** один контролируемый дефект → агент получает отчёт
нужного CI → указывает конкретное падение и источник → предлагает или делает
разрешённое исправление → новый CI подтверждает результат → ревью использует
новые доказательства.

**Критерии готовности и доказательства:** каждый вывод связан с конкретными
run, attempt, commit и отчётом; старые или неполные результаты не позволяют
объявить работу проверенной; факты отделены от гипотез. Сохранены ссылки на
доказательства полного пилотного цикла. Проверки форматов и обработки ошибок
выполняются в CI при изменении harness. Описаны восстановление после ошибок,
совместимость форматов и границы действий агента.

**Не входит в первый пилот:** автоматический merge/deploy, отдельная
платформа хранения, бессрочная история, все возможные отчёты и проверки по
расписанию без установленной необходимости. Это будущая задача Level 4;
запись в backlog не включает реализацию или изменение текущего CI.

## Общий технический долг (из старого `NEXT_TODO.md`, 2026-07-30)

> Часть пунктов ниже может быть уже устаревшей или частично сделанной — не проверялось построчно против кода при слиянии.

- [x] Проверить все 500 ошибки и заменить на соответствующие HTTP коды — закрыто в Sprint 0.4, см. `changelog.md`.
- [ ] ~~Создать систему миграции для проекта (Liquibase)~~ — **вероятно устарело**: Liquibase уже внедрён и используется (schema defined through V11; см. `changelog.md` Sprint 0.3)
- [ ] Проверить структуру базы данных: constraints, FK, cascade, индексы, типы данных, связи — частично покрыто Sprint 0.3, но периодический ревью остаётся полезным
- [~] Постепенно переписать существующие сложные Hibernate/JPQL-запросы на PostgreSQL SQL; простые CRUD и derived lookups пока могут оставаться на Spring Data JPA. Статические feature-local запросы размещать в существующем Spring Data repository через `@Query(nativeQuery = true)` с минимальной scalar interface projection; динамические, batch/reporting и требующие ручного маппинга запросы — через `NamedParameterJdbcTemplate`. Deck list queries уже переведены; остальные запросы мигрировать в scope затрагиваемой функции с PostgreSQL Testcontainers regression-покрытием.
- [x] Установить правило: новые сложные `JOIN`, агрегации, отчётные и нетривиальные фильтрующие запросы пишутся на PostgreSQL SQL. Не добавлять JPQL/HQL и `select new ...`; выбирать между статическим `@Query(nativeQuery = true)` и `NamedParameterJdbcTemplate` по сложности и динамичности запроса.
- [ ] Установить правило: Lombok + Constructor Injection вместо `@Autowired` на полях — **вероятно уже стандарт в коде** (см. `@RequiredArgsConstructor` в существующих сервисах), проверить остались ли исключения
- [ ] Вынести `getCurrentUserId` в общий метод/сервис — **вероятно уже сделано** через `SecurityUtils.getCurrentUserId()`/`getCurrentUserEmail()` (см. `backend/AGENTS.md`, `CONVENTIONS.md`), проверить не осталось ли дублей в контроллерах/сервисах
- [ ] Продумать UX и логику прохождения карточек (флэшкарты/quiz/input режимы) — **терминология устарела** (`card_desc` → сейчас `deck`); функционально во многом уже покрыто `docs/features/learning-flow.md` (enroll → study-cards → review → progress), уточнить что именно осталось не реализованным сверх этого
- [ ] Разработать Learning Mode для дек — **терминология устарела** (`card_desc` → `deck`), см. предыдущий пункт; базовый learning mode уже описан в `docs/features/learning-flow.md` и реализован на Level 0
- [ ] **Optional — проверить поведение и архитектуру Bulk Retry** (без привязки к спринту).
  На тестовой колоде пройти повтор одного слова и всех позиций, доступных к повтору.
  Сверить результат с ожиданиями владельца продукта: какие слова отправляются повторно,
  куда попадает успешно созданная карточка и что видит пользователь при ошибке запроса.
  Проследить этот же сценарий через `useBulkGeneration`, Redux и API. Зафиксировать,
  насколько понятно распределена ответственность, и обосновать рефакторинг, только если разбор выявит конкретную проблему.
