# Leaderboard integration

The implementation was brought from `LabX_leaderboard_backend` and integrated into the existing application.
It follows [ER 1.13](<../Labx ER 1.13.puml>) and the `/leaderboard` operation in the
[unified OpenAPI](<../openapi (3).yaml>). The ER remains unchanged; filter-option
additions to the unified contract are documented in [Filter integration](filters.md).

## Endpoint and testing

`GET http://localhost:8080/api/v1/leaderboard`

| Mode | Query |
| --- | --- |
| Global LabX | `leaderboard_scope=global&type=labx` |
| Domain LabX | `leaderboard_scope=domain&type=labx` |
| Global LabX Pulse | `leaderboard_scope=global&type=labx_pulse` |
| Domain LabX Pulse | `leaderboard_scope=domain&type=labx_pulse` |

Scope defaults to `global`; type defaults to `labx`. The structured OpenAPI parameter is `leaderboard_scope`.
Its prose example still uses the outdated `scope` and omits the `/api/v1` server prefix; do not use that example.

Import [the Postman collection](../examples/LabX-Leaderboard.postman_collection.json), start `main.py`,
and send its requests. The first six expect 200; the last two intentionally expect 400. The collection uses
`base_url=http://localhost:8080` and the same locally configured founder as Profile. For `AUTH_ENABLED=true`,
set collection Authorization to Bearer Token using a signed-in founder's access token. Request bodies are empty.

Optional filters:

- `domain=<UUID>`: repeat the query key for multiple **eligible** domains; duplicate or ineligible IDs return 400.
- `stage`: `Discover`, `Validate`, `Build`, `Launch`, or `Grow`.
- `level`: positive integer within the stage.
- `search`: case-insensitive name/username substring, up to 100 characters; surrounding whitespace is ignored.
  `%` and `_` are literal characters, not SQL wildcards.

Stage, level and domain must match the same roadmap. With no additional filter, `data` contains `kpi` and
`rankings`. With any nonempty filter, `data` contains only `rankings`; `kpi` is omitted. Search misses return
200 with `items: []` and `total_items: 0`. All matches are returned without pagination. The first three items
provide the leaders. Dropdown choices are now available from [the Filter API](filters.md).
The Dashboard endpoint remains outside this integration.

## Architecture and shared behavior

`routes/leaderboard.py -> controllers/leaderboard_controller.py -> service/leaderboard_service.py -> repository/leaderboard_repository.py`

The route is composed through `routes/routes.py` alongside Profile, Passport and the five original ZIP routes.
It uses the existing database session, `auth_service.get_current_user`, configuration and request-ID middleware.
Query/response schemas live in `models/leaderboard_schemas.py`; pure query validators live in `validators/`.
The repository uses parameterized PostgreSQL queries with no writes or per-founder queries: at most two reads
for LabX and three for Pulse.

The leaderboard contract uses `status: "success"` or `"error"` and an error object. Profile/Passport retain their
numeric status envelopes. The route applies its own 400/401/500 translation, including shared auth-provider
failures becoming a safe 500. Missing, anonymous, inactive or non-founder identities return 401. Success and
error bodies use the same request ID as `X-Request-ID`, and responses have `Cache-Control: no-store`.

## Ranking and ER mappings

| Source | Use |
| --- | --- |
| `users` | Active founders, name, username, LabX points and assessment eligibility |
| `roadmaps`, `domains` | Active owned roadmaps in active domains; one displayed row per founder |
| `level_progress`, `levels`, `stages` | Current stage/level; in-progress takes precedence over completed |
| `mission_submissions` | Approved active mission count and activity date from `submitted_at`, then `ai_assessed_at` |
| `user_quests` | Active nonblank quest responses, dated by `created_at`, contribute streak days |

LabX sorts points descending, then name and account UUID. `global_rank` always preserves the unfiltered global
LabX points rank. Displayed `rank` starts at 1 for the selected population. Global mode includes founders with
no roadmap; domain, stage and level are then null. Usernames have exactly one leading `@`.

Pulse gives equal weight to min-max-normalized points, streak days and completed missions in the final matching
population. Constant metrics contribute zero; exact fractions avoid floating-point tie errors. Ties use name
and UUID. Points and global rank retain their LabX meaning. The leading-score KPI is the highest points balance,
even if another founder leads Pulse. KPI current rank is null when the caller is outside the selected population.

Streaks use distinct UTC dates. The latest activity must be today or yesterday, and the first missing day ends
the streak. Multiple activities on a day count once. Future-dated events are excluded. Undated approved
submissions count as completed missions but do not add streak days. Quests do not add completed missions.

The original implementation's ER conventions are preserved: `users.labx_points` is the approved balance;
`assessment_completed` plus active owned roadmaps determines eligible domains; nonblank active quest responses
represent completed quest activity. ER 1.13 has no points approval ledger, assessment-to-domain key, or quest
completion-status/date columns. ER timestamps are assumed to contain UTC values.

No ER columns or tables are added. The ORM projections now include the existing mission timestamps and
`user_quests` fields. Compatibility revision `0003_leaderboard_compatibility` checks these read dependencies;
it only records the Alembic revision and does not change application schema/data.

## Missing quest tables in an existing database

Global Pulse needs `user_quests` even when no quest activity has been recorded. If the table is absent,
PostgreSQL raises `UndefinedTableError` (`42P01`) and the API returns a safe 500. An empty Domain Pulse
population can still return 200 because it skips the activity query. That does not verify the quest schema.

For installations missing **both** `quests` and `user_quests`, the reviewed deployment script
[install_missing_er113_quest_tables.sql](../scripts/sql/install_missing_er113_quest_tables.sql)
creates exactly the two tables defined in ER 1.13, including the user/quest foreign keys. Obtain database-owner
approval before applying it to a shared database. It is separate from the compatibility-only Alembic revisions,
is atomic, and fails if either table already exists. It does not modify existing tables or insert sample data.
RLS is enabled on the new tables without client-access policies. Backend reads require a role with appropriate
privileges that owns the tables or can bypass RLS; direct client quest access needs separately defined policies.

After installation, run the compatibility check and repeat Global Pulse. Do not work around a missing table
by returning invented zero activity or dropping quest activity from the scoring formula.

## Automated checks

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_leaderboard_api.py tests/test_leaderboard_schema.py -q
```

For real SQL coverage, use an isolated PostgreSQL database whose name starts with `labx_test_`:

```powershell
$env:LABX_TEST_DATABASE_URL = 'postgresql+asyncpg://test_user:test_password@127.0.0.1:5432/labx_test_leaderboard'
.\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:LABX_TEST_DATABASE_URL
```

Leaderboard SQL tests restrict the search path to temporary tables and PostgreSQL built-ins, then roll back.
Tests do not use the application `DATABASE_URL` or real Supabase Auth. Production RLS and performance at real
data volumes need separate deployment checks; the unpaginated Pulse list is sorted in memory.
