# Changelog

История завершённых спринтов. Текущие задачи: `docs/roadmap/current-sprint.md`. Общий план: `docs/roadmap/roadmap.md`.

## Sprint 2.1 — Полный фронтенд ✅ ЗАВЕРШЁН

**Завершён 2026-12-22.** Реализованы и проверены 18 страниц локального приложения.
По итогам PR [#36](https://github.com/troloko8/ll-helper/pull/36),
[#37](https://github.com/troloko8/ll-helper/pull/37) и
[#38](https://github.com/troloko8/ll-helper/pull/38) прошли 390 frontend-тестов
и 217 backend-тестов. [CI на master](https://github.com/troloko8/ll-helper/actions/runs/50841648872) прошёл.
Отдельную визуальную сверку исключили по решению владельца проекта.
Серверную отмену Bulk AI и решение о первой публикации перенесли в
[backlog Level 3](backlog.md#level-3--production-candidate-детали).

### Цель и границы на момент планирования

**Цель:** завершить основные продуктовые страницы и пользовательские состояния
по принятому Stitch-дизайну, чтобы LLHelper был цельным локальным приложением.
Публичный deployment не входит в этот спринт и рассматривается отдельно только
после завершения frontend.

**Источник дизайна:** `docs/frontend/DESIGN.md` описывает общий визуальный
контракт, `docs/frontend/design-reference/MANIFEST.md` — актуальные ресурсы
Stitch, а `docs/frontend/integration/FRONTEND_INTEGRATION_MAP.md` — принятые
маршруты и границы backend-контрактов. Prototype-only элементы не становятся
фичами автоматически.

**Integration freeze:** новые продуктовые экраны и функции не добавляются, пока
не закрыт раздел 4 «Sprint 2.1 integration/stability gate». Допустимы только
исправления целостности данных, runtime foundation, контрактов, quality gates,
документации и обнаруженных регрессий текущего scope.

### 1. Проверка уже реализованного frontend

- [x] Сверить реализованные `/login`, `/register`, `/onboarding/profile`,
  `/created`, `/discover`, `/decks/new`, owner/public Deck Details, `/learning`,
  Learning Deck Details и `/study` с соответствующими desktop/mobile экранами
  и состояниями из Stitch; исправить существенные расхождения.
- [x] Проверить единый app shell, навигацию, адаптивность, клавиатурную
  доступность и видимость всех реализованных маршрутов из интерфейса.
- [x] Для существующих страниц подтвердить loading, empty/no-results, API error,
  retry, validation, submitting и conflict states там, где они предусмотрены
  manifest и реальным API-контрактом.

### 2. Основные недостающие страницы и функции

- [x] Реализовать Card Details по маршруту
  `/decks/:deckId/cards/:cardId` и полный Card Editor по маршруту
  `/decks/:deckId/cards/:cardId/edit`, включая редактирование, удаление,
  подтверждение destructive action и честные loading/validation/error states.
- [x] Реализовать Edit Deck по маршруту `/decks/:deckId/edit`: загрузка текущих
  данных, validation, visibility mapping, сохранение и удаление.
- [x] Завершить Discover: поиск, фильтры, сортировка и pagination/load-more.
  Показывать только те controls, которые поддержаны согласованным API.
- [x] Реализовать Creator Profile и список публичных колод автора по маршруту
  `/creators/:username`.
- [x] Реализовать общий Progress dashboard по маршруту `/progress`.
- [x] Завершить отдельный bulk AI generation flow и показать частичный результат
  без silent skip: отдельный маршрут и feature, canonical Input/Generating/Results,
  созданные карточки отдельно от неуспешных со стабильным кодом и безопасным
  сообщением ошибки.
### 3. Покрытие состояний Stitch

- [x] Для Learning, Created, Discover, Owner Deck Details и Progress реализовать
  или подтвердить canonical loading, API error и empty/no-results states.
- [x] Для Create/Edit Deck и Add/Edit Card реализовать canonical validation,
  conflict, submitting и submission-error states.
- [x] Для Study подтвердить loading, API error, all-caught-up и
  session-complete states без изменения принятой learning-семантики.
- [x] Где отдельного mobile-экрана в Stitch нет, сделать адаптивную версию из
  desktop reference по общему design system; отсутствие mobile Edit Deck или
  Card Details не означает, что mobile experience можно пропустить.
- [x] Не реализовывать prototype-only social controls, ratings, likes, follows
  и bookmarks без отдельного продуктового решения и API-контракта.

### 4. Sprint 2.1 integration/stability gate

Следующие пункты являются release blockers для закрытия спринта. Новый
продуктовый scope не добавлять до их завершения.

#### 4.1 Целостность learning data

- [x] Разделить семантику создания и обновления карточки: создание должно
  добавлять progress, а обычное обновление существующей карточки не должно
  запускать повторное lifecycle-действие.
- [x] После manual, single-AI и каждого успешного bulk-AI создания карточки
  создавать `NEW UserCardProgress` для каждого существующего `ACTIVE`
  enrollment этой колоды. Операция должна быть пакетной и идемпотентной,
  опираться на существующий unique constraint и не создавать дубликаты.
- [x] Восстановить уже пропущенные progress rows для карточек, добавленных после
  enrollment до исправления. Backfill должен быть повторяемым и проверять только
  отсутствующие пары enrollment/card.
- [x] Покрыть regression tests: manual create, single-AI create, частично
  успешный bulk create, несколько ACTIVE enrollments, отсутствие progress для
  неактивных enrollments, повторный запуск/backfill и update без дубликатов.
- [x] Подтвердить, что новые и восстановленные карточки сразу видны в Study,
  Learning Deck Details и aggregate Progress.

#### 4.2 Runtime foundation и identity contracts

- [x] Исправить startup bootstrap: success, profile `404`, auth `401`,
  network error и `5xx` должны переводить session из `initializing` в
  определённое terminal/retryable состояние. Бесконечный initial loader
  недопустим.
- [x] Добавить bootstrap regression tests для network error, `5xx`, retry и
  успешного восстановления без потери корректного token/session state.
- [x] Определить и внедрить единый URL-safe slug-контракт для `username`:
  допустимые символы, нормализацию и регистр, уникальность, backend validation,
  совместимость существующих данных, frontend routing, прохождение допустимых
  encoded-значений через реальные Spring endpoints, Postman и нормативные
  API-документы.
- [x] До добавления username constraint проверить существующие данные на
  несовместимые значения и case-insensitive collisions; определить безопасную
  migration/compatibility policy.
- [x] Определить и реализовать политику актуальности/инвалидации `currentUser`,
  включая повторный вход, завершение профиля и будущие profile mutations.
- [x] После mutations корректно инвалидировать связанные списки, details,
  `currentUser` и progress; не маскировать отсутствие backend-возможности
  локальным mock state.

#### 4.3 Deck/Card lifecycle

- [x] Принять и записать одно явное решение Sprint 2.1 для удаления Deck/Card:
  гибридное удаление — hard delete без learner data, иначе application-managed
  soft delete. Зафиксировать влияние на cards, enrollments любого статуса и
  `UserCardProgress`, ожидаемые HTTP errors и отсутствие recovery UI/API.
- [x] Привести backend behavior, database constraints, confirmation copy,
  regression tests и нормативные architecture/database/API документы к
  выбранному lifecycle. Не оставлять UI hard delete при неоднозначном контракте.
- [x] Ограничить решение границами Sprint 2.1: restore и production purge не
  реализуются; CASCADE остаётся только для разрешённой physical-delete ветки,
  а purge/retention/audit и CASCADE-vs-RESTRICT review перенесены в Level 3.

#### 4.4 Quality gate и CI

- [x] Вернуть зелёный `npm run format:check`; устранить все восемь известных
  frontend formatting failures.
- [x] Вернуть чистый `git diff --check`; устранить trailing whitespace во всех
  известных frontend/backend-файлах.
- [x] Добавить полноценный GitHub CI (подтверждено hosted-запусками
  [PR](https://github.com/troloko8/ll-helper/actions/runs/41607400596) и
  [master](https://github.com/troloko8/ll-helper/actions/runs/41864798148)):
  - frontend install, test, lint, format check и production build с bundle
    budgets;
  - backend `./mvnw verify`;
  - agent-context validator;
  - существующий nginx check.
- [x] CI не должен считать backend проверенным, если Maven dependencies или
  Maven Central недоступны: такой job должен завершаться явной ошибкой.
- [x] Подтвердить frontend и backend checks на чистом checkout, а не только в
  локальном рабочем дереве: hosted
  [PR](https://github.com/troloko8/ll-helper/actions/runs/41607400596) и
  [master](https://github.com/troloko8/ll-helper/actions/runs/41864798148).
- [x] Очистить обязательный frontend test run от известных неожиданных
  `stderr`-предупреждений: добавить отсутствующие MSW handlers для
  `GET /api/v1/learning/decks` в onboarding error-сценариях, корректно ожидать
  асинхронные обновления `RouterProvider`/`BulkGenerateCardsPage` через RTL и
  устранить предупреждение о отсутствующем `HydrateFallback` в router error
  test setup. Критерий закрытия: `npm run test:run` проходит без этих
  предупреждений и без blanket-подавления `console`.
#### Остатки Sprint 2.1 audit после CI

Выполнено: required PR/checks для `master` подтверждены hosted PR и master CI
выше; известные frontend test warnings устранены отдельным пунктом выше.
Оставшиеся пункты закрывать по одному, с отдельным PR и evidence:

- [x] Разобрать отключённый `reset_shouldClearBucket_whenCalled`: ручной сброс
  bucket не входит в действующий контракт и не используется production-кодом;
  фиктивный тест удалён без нового API. Evidence: оставшиеся unit tests
  `UserRateLimiterTest`, `backend verify` и полный `check-all.sh`.
- [x] Синхронизировать текущие статусы §4.5: architecture, backend inventory и
  integration map согласованы с DECK-07, LEARN-07, CARD-02 и текущими flows;
  исторические статусы явно отделены. Evidence: существующие Postman requests
  для creator/progress/bulk не требуют изменения API; agent-context validator.
- [x] Добавить GitHub Actions Job Summary для CI до решения об artifacts:
  показывать результаты frontend/backend tests и фактические bundle sizes рядом
  с действующими budgets, включая полезную сводку при падении соответствующего
  шага. Не менять тестовые требования и bundle budgets. Evidence: читаемые
  summaries в [PR](https://github.com/troloko8/ll-helper/actions/runs/49847098300),
  на [master](https://github.com/troloko8/ll-helper/actions/runs/49847512135) и
  в [контрольном красном запуске](https://github.com/troloko8/ll-helper/actions/runs/49775754410).
- [x] Принять политику CI artifacts отдельно: оценить полезность отчётов,
  retention и стоимость хранения без повышения bundle budgets. Evidence:
  записанное решение; при выборе artifacts — hosted CI с отчётами об упавших
  тестах. Принята [политика хранения на 14 дней](../testing/testing-strategy.md).
  В [красном CI](https://github.com/troloko8/ll-helper/actions/runs/49775754410)
  проверены SHA-256 обоих ZIP и элементы failure в XML. Vitest указал
  `reports a controlled test failure when the CI probe is enabled`,
  Surefire — `summaryProbe_shouldFail_whenEnabled`.
- [x] Проверить автоматическое покрытие существующих сценариев §§5.1/6 без
  нового E2E framework и product scope. Evidence: матрица сценарий → тест,
  focused regression tests для подтверждённых пробелов и список того, что
  остаётся для ручной проверки.
- [x] Пройти ручную desktop/mobile регрессию §6 на чистых данных. Evidence:
  браузер, viewport, тестовые пользователи, фактические результаты сценариев;
  каждый найденный дефект — отдельный цикл исправления и повторный проход.
- [x] Финально закрыть audit после предыдущих пунктов: повторить полный
  `bash scripts/check-all.sh`, подтвердить required checks и контрольный CI
  на `master`, затем обновить соответствующие Done Criteria. Evidence: ссылки
  на проверки и результаты ручной регрессии в §6. После слияния
  [PR с браузерной проверкой](https://github.com/troloko8/ll-helper/pull/10)
  полный локальный gate прошёл в отдельном чистом клоне `072ff48` с Node 24
  и Java 21: 376 frontend-тестов, 215 backend-тестов, bundle budgets,
  валидатор agent-context и nginx. Все четыре обязательных job прошли в
  [PR CI](https://github.com/troloko8/ll-helper/actions/runs/49855194918) и
  [контрольном master CI](https://github.com/troloko8/ll-helper/actions/runs/49855765952).

**Матрица существующих сценариев §§5.1 и 6**

| Сценарий | Автоматическая проверка | Что подтвердить в браузере |
|---|---|---|
| Editors: изменение, валидация, отправка, удаление, чужой контент | `edit-card-page.test.tsx`, `edit-deck-page.test.tsx`: блокировка при сохранении, ошибки полей, отмена, подтверждение перед запросом, запрет действий для чужого объекта | Доступность действий и диалога на двух ширинах |
| Discover → Public Deck → Creator | `discover-page.test.tsx`: загрузка, пустой поиск и retry. `app/router/router.test.tsx`: открытие колоды, переход по username, повтор загрузки профиля после 503 и Back к колоде | Поиск, прямой URL и перезагрузка профиля |
| Enrollment и Progress | `public-deck-details-page.test.tsx`: подтверждённый и неподтверждённый 409. `progress-page.test.tsx`: счётчики, ссылка на колоду, loading/empty/retry | Две сессии, фактические данные Progress и обработка конфликта |
| Enrollment → новые manual/single-AI/bulk-AI карточки → Study/Progress | `add-card-form.test.tsx`, `CardServiceImplTest`: создание и частичный успех. `LearningRepositoryTest.insertMissingForActiveEnrollments_shouldCreateNewProgressIdempotently`: NEW, Study, агрегаты, повтор без дубликатов | Пройти цепочку с автором и учеником через реальный API |
| Bulk Results и возврат из View/Edit | `bulk-generate-cards-panel.test.tsx`: смешанный результат и возврат после навигации. `card-details-page.test.tsx`, `edit-card-page.test.tsx`: Back/Save/Cancel и безопасный прямой вход | Refresh, история браузера, видимость результата на mobile |
| Desktop/mobile навигация | `app-shell.test.tsx`: активный раздел, переход и сворачивание меню. `router.test.tsx`: прямой вход в Progress и редакторы | Полная цепочка §6, расположение и доступность контролов |

Тесты страниц и компонентов находятся в `frontend/src`, сервисов и репозиториев —
в `backend/src/test/java`. Регрессия относится к реализованным сценариям.
Серверная отмена остаётся
отдельной задачей §5.1.

**Порядок выполнения четырёх задач аудита**

1. Подтвердить Job Summary и политику artifacts в одном PR. Сопоставить красные
   jobs с проваленными тестами в ZIP, проверить отчёты зелёных PR и master.
2. Для каждого существующего сценария §§5.1/6 зафиксировать действие, ожидаемый
   результат, путь к тесту и проверяемое утверждение. Для пробелов добавить
   минимальные регрессионные тесты и выполнить их. Визуальные состояния,
   требующие браузера, передать в список ручного прохода.
3. Поднять локальное приложение с изолированными тестовыми данными. Выполнить
   цепочки §6 на desktop и mobile, записать браузер, размеры viewport, роли,
   ожидаемый и фактический результат. Для каждого дефекта воспроизвести сбой,
   исправить его, проверить тестом и повторить затронутый маршрут.
4. Сверить матрицу и ручные результаты, выполнить полный локальный gate на
   чистом checkout, проверить обязательные checks и контрольный запуск master.
   Отметить только подтверждённые критерии с привязкой к коммиту и запуску.

Для каждой задачи выполнить локальные проверки и `bash scripts/check-all.sh`,
проверить diff, отправить отдельную ветку, открыть PR и дождаться CI последнего
коммита. При ошибке сопоставить Summary, логи и XML того же запуска, устранить
причину и повторить локальную и hosted проверки. После зелёного CI и обязательных ревью слить PR,
проверить CI на master и перейти к следующей задаче от этого коммита.

Остановить текущую сессию через 30 минут от старта, включая ожидание CI.
Другие основания остановки — все четыре задачи подтверждены, требуется решение
владельца о продуктовом поведении или действиях с реальными данными,
либо необходимый доступ или сервис недоступен после диагностики. При остановке
записать ветку, PR, последний результат и ближайшее незавершённое действие.

#### 4.5 Документальная консистентность

- [x] Обновить implemented scope и дату в
  `docs/architecture/current-architecture.md`: отразить aggregate Progress,
  Creator Profile, Discover contract и bulk AI partial-result flow.
- [x] Синхронизировать current summary/discrepancy sections
  `BACKEND_CONTRACT_INVENTORY.md` с реализованными DECK-07, LEARN-07 и
  CARD-02; не оставлять их одновременно implemented и missing/open.
- [x] В `FRONTEND_INTEGRATION_MAP.md` сохранить historical snapshot только с
  однозначной маркировкой. Текущий статус G-07/G-09/G-10 и Creator/Profile,
  Progress, bulk AI должен читаться без обращения к противоречащим summary.
- [x] После lifecycle, username, progress-provisioning или bootstrap изменений
  синхронно обновить соответствующего нормативного владельца, Postman и
  integration docs по repository routing rules.

| Сценарий | Реализация и регрессия | Документ и запрос |
|---|---|---|
| Удаление Deck/Card | `DeckServiceImpl.delete`, `CardServiceImpl.delete`; обе ветки в `DeckServiceImplTest` и `CardServiceImplTest` | [Политика сохранения learner data](../database/relationships.md), [DECK-05 и CARD-06](../frontend/integration/BACKEND_CONTRACT_INVENTORY.md); Postman Cleanup → Delete Deck / Delete Card |
| Username и Creator Profile | `UsernameSlug`, `UsernameSlugTest`, `DeckControllerTest.getCreatorPublicDecks_shouldDecodeValidEncodedSlug`, `router.test.tsx` | [Маршрут /creators/:username](../frontend/integration/FRONTEND_INTEGRATION_MAP.md), USER-03 и DECK-07; Postman передаёт `encodedTestUsername` в оба запроса |
| Карточка после enrollment | `CardServiceImpl` вызывает `ActiveEnrollmentCardProgressProvisioner`; `LearningRepositoryTest.insertMissingForActiveEnrollments_shouldCreateNewProgressIdempotently` | [Создание NEW progress](../features/learning-flow.md); результат доступен через Postman Get Learning Deck Details |
| Bootstrap | [bootstrapSession](../../frontend/src/app/session-bootstrap.ts) и [тесты success, 404, 401, network/5xx и retry](../../frontend/src/app/session-bootstrap.test.ts) | [Состояния сессии](../frontend/integration/FRONTEND_INTEGRATION_MAP.md), USER-07; Postman GET /users/me |

### 5. Оставшаяся интеграция и cleanup

#### 5.1 Интеграционные задачи

- [x] Сохранять контекст bulk Results при переходе к созданной карточке через
  View или Edit: возврат должен вести к результатам генерации текущей колоды,
  включая переходы после Save/Cancel, а прямое открытие Card Details/Edit должно
  безопасно возвращать к deck. Добавить regression tests для обоих сценариев.
- [x] Добавить Retry для одного failed title и Retry all failed в bulk results,
  уважая `inputIndex`, `code`, `message` и `retryable`.
- [x] Устранить дублирование карточки публичной колоды между Discover и Creator
  Profile: вынести общую `PublicDeckCard` в `entities/deck/ui` с булевым
  `showOwner`, едиными Public/Enrolled badges, языками, card count, detail-link,
  стилями и тестами; page-specific grid и request states оставить в страницах.
- [x] Сверены 24 запроса frontend с API принятого объёма Sprint 2.1. Новых
  endpoints, DTO и правил серверной валидации не потребовалось. Исправлены
  сохранение неизменённых синонимов с запятыми и показ ошибок отдельных
  синонимов в формах создания и редактирования. На изолированной БД проверены
  ответы 400 для невалидных элементов и 403 для попыток записи чужой карточки.
- [x] Проверено и дополнено регрессионное покрытие исправленных сценариев.
  В AppShell закреплена активная навигация. Формы карточек проверяют ошибки
  элементов списка и сохранение синонимов. CardControllerTest проверяет
  границу 100/101 символ, индекс ошибки и отсутствие записи при отказе.
  StudyPage проверяет сохранение ответа после 503 и однократный учёт
  успешной повторной попытки в итогах сессии.
  Повторно использованы проверки Bulk Retry и возврата из View/Edit,
  восстановления сессии, прав владельца, пополнения зачисленной колоды,
  Study и Progress. Изменение ширины окна проверено вручную в разделе 6.


#### 5.2 Поэтапное приведение нейминга

Проверять и исправлять области по отдельности, начиная с bulk generation; один
пункт — отдельный ограниченный refactor с обновлением затронутых consumers и
тестов. Найденные ниже имена — кандидаты для контекстной проверки, а не команда
автоматически заменить каждое совпадение. Применять frontend Naming из
`frontend/CONVENTIONS.md`; для backend сначала согласовать Java-эквивалент в его
собственном owner. Префикс boolean выбирать по смыслу (`is` / `has` / `can` /
`should` / `needs`), не подставлять `is` механически.

Граница всех этапов: не менять поведение, пользовательские тексты, JSON и HTTP
контракты, query/path параметры, имена в БД, публичную семантику, framework- и
DOM-контракты ради нейминга. Не переименовывать механически JPA/Lombok свойства,
Spring Data методы, параметры запросов, SQL aliases или MapStruct mappings:
они могут быть связаны с runtime-контрактами. Внешние имена сохранять, при
необходимости давать локальный domain alias; изменённые внутренние exports,
Redux actions и их consumers обновлять атомарно.

**Frontend**

1. [x] Bulk Card Generation — `features/bulk-generate-cards` и связанные page
   tests: уточнить `draft`, `parsed`, `text`, `line`, `seen`, `result`, props,
   actions и boolean-предикаты. Различать индекс исходной строки и индекс
   отправленного элемента; серверный `inputIndex` не менять. Сохранить per-deck
   state, защиту от stale `requestId` и результаты при route navigation.
2. [x] Add/Edit Card — `features/add-card`, `features/edit-card`,
   `entities/card` и связанные страницы: проверить форму, normalization и
   callbacks; уточнить `applied`, локальные `response`, `value`, `item` и их
   смысловые аналоги, не меняя wire DTO и валидацию.
3. [x] Create/Edit Deck и Deck Details — `features/create-deck`,
   `features/edit-deck`, `entities/deck`, owner/public deck pages: проверить
   form state, visibility, callbacks и имена результатов. Сохранить внешние
   `isPublic`, `enrolled` и параметры API.
4. [x] Discover, Created и Creator Profile — `pages/discover`, `pages/created`,
   `pages/creator-profile`: проверить search/filter/sort/pagination и имена
   элементов; уточнить локальные `draft`, `value`, `item`, `filtered`, не меняя
   URL search params и API-поля. Согласовать работу с отдельной задачей об общей
   карточке публичной колоды ниже, чтобы не делать два конфликтующих refactor.
5. [x] Learning, Study и Progress — `features/enroll-deck`,
   `features/review-card`, `entities/learning`, `pages/learning`,
   `pages/learning-deck-details`, `pages/study`, `pages/progress`: проверить
   `featured`, `item`, `result`, локальные `value` и callbacks; не менять
   внешние `correct`, статусы и learning-семантику.
   В Study уточнены имена счётчиков просмотренных карточек и верных ответов.
6. [x] Auth и профиль — `features/login`, `features/register`,
   `features/logout`, `features/complete-profile`, `entities/session`,
   `entities/user` и связанные страницы: проверить auth/profile orchestration,
   `applied`, локальные `response`/`result` и имена предикатов; сохранить
   session lifecycle и контрактные имена.
   Уточнены имена результата входа, запроса текущего пользователя и его
   результата, а также признака привязки серверной ошибки к полю в трёх формах.
7. [x] Общая инфраструктура frontend — `app`, `shared/api`, `shared/ui`,
   `widgets/app-shell`, `widgets/public-form-layout`: проверить локальные
   `data`, `result`, `payload`, имена предикатов и экспортируемые props.
   Оставить уместные Redux/framework и native UI имена (`state`, `open`,
   `required`, `disabled`) на их границах.
   Нейминг проверен. Обязательных правок не выявлено.
8. [x] Завершить аудит остальных `pages`, `entities`, `features`, `widgets` и
   тестовых helpers, включая slices без подтверждённых находок выше; исправить
   только реальные неоднозначности. Отдельно оценить ESLint enforcement после
   аудита, не включать массовый denylist без проверки исключений и стоимости.
   После аудита уточнены имена в коде и тестовых helpers. Общий запрет имён
   затронул бы и допустимые случаи, например `state` в тестах Redux.
   ESLint оставлен без изменений. Стоимость новых правил не измерялась.

**Backend**

1. [x] Согласовать и закрепить Java naming для переменных, функций, типов и
   boolean-предикатов в `backend/CONVENTIONS.md`, учитывая Java/Spring/JPA/
   Jackson/MapStruct соглашения. Frontend-правила и суффикс `Dto` не переносить
   механически; сохранить уже действующие серверные wire- и DB-контракты.
2. [x] AI generation — `ai/provider`, `ai/parser`, `ai/service`, `ai/util`:
   проверить смысл локальных `response`, `text`, промежуточных результатов и
   методов. Не менять provider request/response или rate-limit поведение.
3. [x] Card и bulk generation — `card/service`, `card/controller`, `card/mapper`,
   `card/repository` и связанные тесты: проверить domain identifiers и
   предикаты. Сохранить `created`, `failed`, `inputIndex`, `retryable`,
   partial-result/rollback семантику и ownership checks.
4. [x] Deck / Discover — `deck/service`, `deck/controller`, `deck/mapper`,
   `deck/repository` и тесты: проверить неочевидные `id`, `value` и локальные
   результаты; сохранить path/query параметры, SQL aliases, projections и
   правила доступа.
5. [x] Learning / Study / Progress — `learning/service`, `learning/mapper`,
   `learning/controller`, `learning/repository` и тесты: проверить, например,
   `DeckCardsData data`, локальные результаты и предикаты; сохранить `correct`,
   статусные поля, выбор карточек и progress-семантику.
6. [x] Auth / User — `auth` и `user`, включая controller/service/mapper и тесты:
   проверить неоднозначные локальные `request`, `response`, `id` и предикаты в
   контексте; сохранить JWT/auth lifecycle, path binding и JSON-поля.
7. [x] Shared backend — `common/security`, `common/exception`,
   `common/logging`, `common/config`, `common/util` и тестовые helpers: проверить
   domain-specific имена, но сохранить framework overrides, servlet-контракты,
   security и error behavior. Проверить остальные реализованные пакеты; marker-
   только модули не считать доказанными нарушениями.

Для каждого пункта сначала установить baseline и область потребителей, затем
проверить затронутые автоматические тесты и сборку; завершать пункт только после
проверки отсутствия изменений контракта и поведения. Если переименование
оказывается несовместимым с внешним контрактом, вынести его в отдельное решение,
а не включать в naming-only этап.

### 6. Ручная desktop/mobile регрессия

- [x] На чистых данных пройти desktop и mobile цепочку:
  Editors → Discover → Creator Profile → Progress → Bulk AI.
- [x] Проверить loading, empty/no-results, API error/retry, validation,
  submitting, conflict, ownership и destructive confirmation states.
- [x] Отдельно проверить enrollment → последующее manual/single-AI/bulk-AI
  добавление карточек → появление карточек в Study и Progress.
- [x] Проверить refresh/direct-entry/back-navigation для Creator Profile,
  Card Details/Edit и bulk Results.
- [x] Записать проверенные браузеры/viewports и найденные исключения в sprint
  evidence; непроверенное поведение не отмечать завершённым.

Проверено 16 декабря 2026 на `0cad915`: встроенный Chromium, production-сборка,
1440×900 и 390×844 CSS px. Отдельный пустой PostgreSQL 16 прошёл Liquibase.
Тестовые профили — `audit_owner` (автор), `audit_reader` (ученик) и
`audit_late` (создан при проверке retry).

| Проход | Фактический результат |
|---|---|
| Editors → Discover → Creator → Progress → Bulk AI | В обоих размерах все пять экранов открылись. На каждом экране ширина содержимого совпала с шириной области прокрутки. На mobile работала нижняя навигация. |
| Состояния | До зачисления Learning показал загрузку и пустой список. Поиск без совпадений вернул No matching decks. После 404 профиля действие Try again загрузило созданного автора. Конкурентное зачисление до нажатия Enroll вызвало конфликт, UI сверил состояние и оставил Start Learning. |
| Редакторы | Колода, созданная через UI и переименованная в UI audit updated, сохранила имя после refresh и появилась в Discover. Пустая форма показала ошибки названия и перевода. Во время AI-запроса поля и кнопки блокировались. Прямой вход ученика в чужой редактор показал Owner access only. Cancel закрыл диалог удаления и сохранил карточку. После подтверждения отдельная тестовая карточка исчезла из инвентаря. |
| Enrollment → пополнение → Study и Progress | В момент зачисления была одна карточка. Автор добавил dos вручную, tres через single-AI, cuatro и cinco в двух bulk-запросах. Ученику Progress показал Total 5 и New 5. В Learning Details появились все пять названий. В Study все пять ответов приняты и сессия завершена. |
| Навигация и обновление | Профиль автора открылся напрямую, после refresh и через ссылку колоды. Back вернул к колоде. Прямой вход в Card Details/Edit вернул в обычный маршрут колоды/карточки. Из Bulk Results действия View/Back и Edit/Save/Cancel вернули сохранённый результат, как и браузерный Back. Полная перезагрузка очищала runtime-состояние bulk согласно [контракту](../features/ai-generation-flow.md), созданные карточки сохранялись. |

#### Функциональная проверка страниц 21 декабря 2026

Сверены маршрутизатор, реализация и поведенческие тесты для 18 страниц
из §0.3 карты интеграции. В таблице перечислены проверенные группы состояний.
В эту проверку не входило визуальное сравнение с оригиналами Stitch.

| Страницы | Проверенные сценарии |
|---|---|
| Login, Register, Complete Profile | Ввод, блокировка повторной отправки, ошибки входа, конфликт email и username, переход к Learning |
| Learning, Learning Deck Details, Study | Загрузка, пустая коллекция и инвентарь, ошибка и повтор, очередь без заданий, ответ и завершение сессии |
| Created, Create Deck, Edit Deck | Пустой список, создание, валидация, сохранение, отмена, подтверждение удаления, отказ чужому пользователю |
| Discover, Creator Profile, Public Deck Details | Фильтры и сортировка, пустая выдача, повтор загрузки, профиль без колод, зачисление и конфликт |
| Owner Deck Details, Add Card, Card Details, Edit Card | Доступ владельца, ручной и AI-ввод, ошибки загрузки и форм, возврат, подтверждение удаления |
| Bulk AI | Ввод, ожидание, ошибка запроса, полный и частичный результат, повтор допустимых строк, возврат после View/Edit |
| Progress | Загрузка, пустая статистика, ошибка и повтор, показатели зачисленной колоды и переход к ней |

В Chromium на отдельном PostgreSQL 16 пройдены регистрация, профиль, вход,
зачисление и открытие Study. Для рабочих страниц после входа проверены ширины
320, 390, 768 и 1440 px с контролем правых границ вложенных элементов.
После исправления таблица Progress и сведения о колодах помещаются при 768 px.
Фильтры Discover можно снова открыть после перехода с 390 на 1440 px.
Активный раздел обеих навигаций и фокус при переходе проверены в AppShell.

## ✅ Критерии завершения Sprint 2.1

- [x] Проверены наличие и работа принятых страниц и пользовательских состояний.
- [x] Отдельная визуальная сверка с оригиналами Stitch исключена из критериев
  завершения спринта по решению владельца проекта как неактуальная.
- [x] Все основные frontend-маршруты доступны через видимую навигацию и имеют
  адаптивное поведение, loading/empty/error states и честный API-контракт.
- [x] Создание и редактирование колод/карточек, Discover, Creator Profile,
  aggregate Progress и Study работают как цельный пользовательский продукт.
- [x] Все пункты Sprint 2.1 integration/stability gate закрыты: learning data
  согласованы, bootstrap имеет terminal/retryable outcomes, lifecycle и username
  contracts приняты, quality gates воспроизводятся в CI, нормативные документы
  синхронизированы.
- [x] Автоматические проверки и ручная desktop/mobile регрессия проходят на
  чистом checkout; frontend/backend/nginx/agent-context jobs зелёные в CI.

## Sprint 1.0 — Vertical Flow ✅ ЗАВЕРШЁН

**Завершён:** 2026-10-08. **Следующий спринт:** Sprint 2.1 — Полный
фронтенд. Ранее запланированный немедленный deployment перенесён в отдельный
необязательный release gate после завершения frontend.

- Через UI подтверждён полный flow: Register → Complete Profile → Created → public Deck → Manual Add Card → Owner Deck Details → Discover → Public Deck Details → Enroll → Learning → Study → persisted progress → Logout/Login.
- Проверены refresh защищённых Created/Learning Details, повторный вход и второй аккаунт: private deck скрыта от другого пользователя, public deck находится и enrol-ится. Текущая private-owner enrollment политика (`403`) сохранена как отдельная deferred-задача, без ослабления privacy границ.
- Desktop/mobile/keyboard, empty/error/retry states проверены пользователем; блокирующих дефектов в изменённых переходах не найдено.
- Newman для DTO группы 4B: 38 requests, 32 assertions, 0 failures. Collection больше не логирует JWT; Enroll прямо проверяет `201` и `userDeckId`, а Learning list/progress перечитываются после enrollment/review.
- Frontend lint, format check, 222 Vitest tests, production build и bundle budget прошли; backend `./mvnw test`: 135 tests, 0 failures/errors, 1 skipped. Nginx draft прошёл локальный `nginx -t`; production proxy/HTTPS не проверялись и относятся к будущему необязательному release gate.
- Level 1 Study сохраняет per-card progress, но намеренно не восстанавливает точную позицию незавершённой queue после refresh/re-login; это требует отложенной модели `StudySession`.

## Sprint 0.1 — Architecture Freeze ✅ COMPLETE

1. Остановить добавление новых фич
2. Описать current architecture
3. Описать DB relationships
4. Описать current learning flow (`docs/features/learning-flow.md`)
5. Описать AI generation flow (`docs/features/ai-generation-flow.md`)

## Sprint 0.2 — Backend Cleanup ✅ COMPLETE

1. 🔴 Добавить ownership check: только owner может создавать/генерировать cards в deck
2. Добавить GlobalExceptionHandler (AI exceptions, 403, 404, 409, 429)
3. Проверить UserDeck/UserCard модель
4. Принять решение: copy vs reference (документально)
5. Добавить/почистить DTO
6. Добавить mappers
7. 🔴 Добавить ownership check для User операций (update/delete) — **SECURITY CRITICAL**
7.2. 🔴 Добавить ownership check для Deck операций (update/delete) — CRITICAL

**8. Rate limiting (защита от abuse)** — детальный план был в `docs/features/rate-limiting-design.md`

- Реализован `UserRateLimiter` (Caffeine Cache, per-user/email) для auth (`login`/`register`), user update, card и deck operations
- Исправлен reset bug глобального AI rate limiter (`ai/util/RateLimiter.java`)
- `RateLimitExceededException` → HTTP 429 через `GlobalExceptionHandler`
- 429 сценарии покрыты `AuthControllerTest` (Sprint 0.4)
- IP-based и distributed (Redis) limiting для auth перенесены в backlog (Level 2)

9. Убран entity leakage из API (`sourceLanguage`/`targetLanguage` в `DeckResponse`, `@Transactional(readOnly = true)`, ручное создание Card/CardReviewResponse перенесено в мапперы)
10. Добавлена validation
11. `validateBulkSize()` вызывается в `CardServiceImpl.createBulk()`
12. Добавлено logging для bulk failures
13. Переименован `CardDesc → Deck` в Java (entity, package, controller, DTO), таблица `card_descs → decks` переименована вручную
14. Настроены hotkeys для IDE

## Sprint 0.3 — Database Control ✅ COMPLETE

1. Добавлен Liquibase, создана V1 migration (baseline)

**Критические проблемы целостности данных Level 0 решены.** Оставшиеся lifecycle и performance improvements перенесены в backlog.

- **Race condition при enrollment:** ✅ РЕШЕНО — `UNIQUE(user_id, deck_id)` на `user_deck_progress` (V2), обрабатывается через `DataIntegrityViolationException`
- **Неполная FK политика:** ✅ РЕШЕНО — FK `user_deck_progress.user_id`/`user_card_progress.user_id` → `users.id` (V4, `ON DELETE CASCADE`)
- **Недостаточно индексов:** перенесено в backlog (Level 2, не критично для MVP)

### Выполнено

- `UNIQUE(user_id, deck_id)` — V2; `UNIQUE(user_deck_progress_id, card_id)` — V3 (конфликт с `idx_ucp_user_card` устранён)
- FK constraints для learning layer (V1, V4, `ON DELETE CASCADE`)
- CASCADE delete для Deck/Card — V5; `CascadeType.ALL` выровнен с DB CASCADE
- User → UserDeckProgress → UserCardProgress CASCADE — V4
- `ddl-auto` переключён с `update` на `validate`; реальная DB схема проверена через `information_schema`
- `Language` enum вместо VARCHAR + DB CHECK constraints, `defaultValue: ''` убран — V6
- CHECK constraints на неотрицательные счётчики в `user_card_progress` — V7
- Дублирующий индекс `idx_user_auth` удалён (оставлен `uk_users_auth_user_id`) — V8
- `@ForeignKey` аннотации добавлены в `Card` (`fk_cards_deck`) и `User` (`fk_users_auth_user`)
- Дублирующие DB constraints убраны из entity классов (`@Table(uniqueConstraints, indexes, check)`, `@ColumnDefault`); созданы `docs/database/schema-ownership.md` и `backend/.windsurf/rules/liquibase-conventions.md`
- `created_at`/`updated_at` и business timestamps перенесены на PostgreSQL DEFAULT/trigger — V9, V10
- Таблица `card_descs → decks` переименована вручную, до Liquibase

### Решено архитектурным решением

- CASCADE delete принят для MVP; soft delete сознательно отложен (см. backlog)
- V4–V6 используют explicit `addForeignKeyConstraint`; V1 legacy inline FK не переписывается (migration immutability); V7+ обязаны использовать только explicit FK
- Entity не должны содержать constraint annotations (`@Index`, `@UniqueConstraint`, `@CheckConstraint`) — Liquibase единственный владелец schema constraints

### Перенесено в backlog

- Pending indexes (`idx_decks_owner`, `idx_ucp_due_cards` и др.) — Level 2
- AuthUser → User cascade / orphan fix (нужен `DELETE /api/v1/me`) — Level 1
- FK delete rules для `fk_decks_owner`, `fk_users_auth_user` — Level 1
- Soft delete для Card/Deck — Level 1

> Запуск Liquibase V1–V10 на чистой PostgreSQL автоматически проверяется через `ApplicationContextLoadsTest` с Testcontainers (Sprint 0.4).

## AI Infrastructure Reorganization — 2026-07-30 ✅ COMPLETE

Проведено вне исходного порядка (изначально планировалось после Level 1 vertical flow), по решению пользователя.

- Создан минимальный root `AGENTS.md` (repo-wide hard gates + documentation-sync gate + roadmap pointers)
- `backend/AGENTS.md` сокращён до backend-specific hard gates + таблица навигации
- `entity-conventions.md`, `testing-conventions.md`, `mapstruct-conventions.md` переехали в `backend/.windsurf/rules/` как glob-правила (были always_on)
- Создан новый `backend/.windsurf/rules/liquibase-conventions.md` (glob на changelog-файлы), вобравший Liquibase-специфичный контент из бывшего `database-schema-ownership.md`
- `documentation-sync.md` переведён на `trigger: model_decision` с содержательным `description`, остался единственным файлом в корневой `.windsurf/rules/`
- `.windsurf/rules/project-roadmap.md` удалён, его роль перенесена в root `AGENTS.md` (2 bullet: где искать статус, когда не читать roadmap)
- Исправлены устаревшие поля `cardDesc`/`cardDescId` → `deck`/`deckId` в `mapstruct-conventions.md`
- Создан `docs/backend/mapstruct-edge-cases.md` — сложные случаи вынесены из основного правила
- Исправлены абсолютные локальные пути в `.windsurf/skills/create-design-note/SKILL.md`
- `LL_Helper_Project_Roadmap.md` разбит на `roadmap.md` / `current-sprint.md` / `backlog.md` / `changelog.md`; `NEXT_TODO.md` влит в `backlog.md`
- Созданы skills `.windsurf/skills/database/` и `.windsurf/skills/testing/` с progressive disclosure references
- `pre-commit-review.md` обновлён на динамическое чтение `current-sprint.md`
- Создан `scripts/check-agent-context.sh`

## Documentation Audit — 2026-08-01 ✅ COMPLETE

- `docs/architecture/current-architecture.md`: removed the historical "Naming Issue: CardDesc → Deck rename" section, the per-day internal changelog table, and the remaining strikethrough `CardDesc` mentions (history lives here in this changelog)
- Fixed "Copy vs reference strategy is not finalized" contradiction — reference model was already accepted in Sprint 0.2 Accepted Decisions
- Fixed Sprint 0.2 decision claiming orphan/delete protection would be handled "in Sprint 0.3" — already resolved via `ON DELETE CASCADE` (V4/V5)
- Removed "auth rate limiting" and "AI Provider abstraction interface" from Level 3 future scope — both already implemented (`UserRateLimiter` on login/register; `AiProvider` interface + `OpenAiProvider`)
- Reworded Sprint 0.3 "all critical issues resolved" claim; split into Выполнено / Решено архитектурным решением / Перенесено в backlog
- Removed unverified "rollback testing" claim — only Liquibase smoke test via `ApplicationContextLoadsTest` is confirmed
- Condensed the Sprint 0.2 rate-limiting sub-task list (8.1–8.16) to a summary
- Validation: `check-agent-context.sh` — 0 FAIL, 0 WARN

## Documentation Audit II — 2026-08-01 ✅ COMPLETE

- Fixed §8 "cascade/delete behavior is unresolved" — contradicted V4/V5, §14/§15 Fixed markers, Accepted Decisions, and this changelog; replaced with the actual resolved behavior
- Fixed §2 claiming indexes were complete alongside V1–V10 — split into "Level 0 integrity constraints/cascades done" vs "performance indexes deferred to Level 2"
- Removed rename-migration artifacts (`will be renamed to deck/`, `← → X`) and `← NEW` markers from the package structure tree (§13)
- Split the Testcontainers mention in §17 so it no longer contradicts the Level 0 `ApplicationContextLoadsTest` smoke test already in place
- Reworded §18 "All endpoints protected" — distinguished the per-user `UserRateLimiter` layer (now includes `POST /cards/bulk-generate`) from the global per-JVM `AiRateLimiter` provider layer
- Removed historical "Recent changes (Sprint 0.2/0.3)" API blocks, trimmed Known Architecture Issues/Architecture Risks to open items only (fixed history now lives only here), merged "Sprint 0.2 Accepted Decisions" into "Accepted Decisions", removed the historical "Sprint 0.2 Priority Decisions" section, and dropped stray sprint labels from §2/§14/§19 headers
- Fixed §12 "Prompt output shape" — removed stray `title` field; `AiCardData` only has `definition`/`synonyms`/`examples`/`translation`, confirmed against `OpenAiProvider.PROMPT_TEMPLATE`

## AI Infrastructure Reorganization — Rules Size & Duplication Reduction — 2026-08-02 ✅ COMPLETE

Follow-up to "AI Infrastructure Reorganization" (2026-07-30); closes the previously flagged "rules still larger than desired for progressive disclosure" gap.

- `.windsurf/rules/documentation-sync.md`: rewritten from a long per-doc procedure (~212 lines) into a compact trigger→doc routing table (~40 lines)
- `backend/.windsurf/rules/testing-conventions.md`: removed the Test Levels table (now only in `.windsurf/skills/testing/SKILL.md`), condensed side-effect verification / test data hygiene / boundary testing / AssertJ / fixtures / `@Disabled` sections to remove overlap with `docs/testing/testing-strategy.md`
- `backend/CONVENTIONS.md` Testing section: removed the duplicated Clock/AssertJ/side-effect/distinct-IDs/threshold-testing block — now a one-line pointer to `testing-conventions.md`
- `backend/.windsurf/rules/entity-conventions.md`, `liquibase-conventions.md`, `mapstruct-conventions.md`: trimmed verbose code examples and repeated explanations while keeping all hard gates
- `.windsurf/workflows/pre-commit-review.md`: merged the 8 numbered review sections into 7, condensed each to its checklist essence, cut the long commit-message example block
- No routing/reference structure changed — `.windsurf/skills/database/` and `.windsurf/skills/testing/` reference layout untouched

## Agent Context Check — 2026-08-02 ✅ COMPLETE

Improved `scripts/check-agent-context.sh` from ~60% to fully functional.

- Added explicit 0-byte / near-empty file detection (catches empty `AGENTS.md`)
- Excluded `__MACOSX/` and `.DS_Store` from recursive `.windsurf`/`AGENTS.md` discovery
- Expanded stale-terms sweep to all `backend/*.md` (e.g. `HELP.md`) and added `Flyway|flyway`
- Added hardcoded sprint reference detection: `'> **Sprint:** Sprint X.Y'`, `Fixes Sprint X.Y Task #N`, `Sprint X.Y Task #N`
- Added static level assertion detection for `.windsurf/skills/` and `.windsurf/rules/` (`current project is Level X`, `project is Level X`, `we are at Level X`)
- Added heuristic contradiction detection for DB indexes in `docs/database/relationships.md` and `docs/database/schema-ownership.md`
- Extended broken-reference check to parse ordinary Markdown links `[text](path)` as well as backtick-wrapped paths
- Added obsolete rule/skill path detection (`database-schema-ownership.md`, `project-roadmap.md`, `security-standards.md`, `LL_Helper_Project_Roadmap.md`)
- Validation run: `FAIL: 0   WARN: 0`

## Sprint 0.4 — Testing (Level 0 Minimum) ✅ COMPLETE

**Done:** 2026-08-08. **Следующий спринт:** Sprint 1.0 — Vertical Flow (см. `docs/roadmap/current-sprint.md`).

Завершён Level 0 — Stable Backend Foundation. Все группы Sprint 0.4 выполнены:

- **Группа 0:** Testcontainers PostgreSQL, shared `TestData.fixedClock()`, `ApplicationContextLoadsTest` (Liquibase V1–V10 smoke), Clock в `LearningServiceImpl`.
- **Группа 1:** unit tests — `LearningServiceImpl`, `UserRateLimiter`, ownership forbidden-сценарии, bulk validation, `AiResponseParser`.
- **Группа 1b:** `@WebMvcTest` контроллеров (`Learning`, `Deck`, `Card`, `User`, `Auth`) — покрыты статусы 400/401/403/404/409/429.
- **Группа 2:** Postman smoke — 32 запроса, 14 тестов/13 assertions, 0 failures; динамические `{{testEmail}}`/`{{testUsername}}`, ID из ответов, Cleanup- и negative-тесты.
- **Группа 3:** domain fixtures — `LearningTestData`, `DeckTestData`, `CardTestData`, `UserTestData`.
- **Группа 4:** `DataIntegrityViolationException` → `409 Conflict` в `GlobalExceptionHandler`, 500-ошибки заменены на специфические HTTP-коды.
- **Группа 5:** завершение спринта — итог перенесён в `changelog.md`, `current-sprint.md` переключён на Sprint 1.0.
