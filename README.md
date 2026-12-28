# LabX Profile, Passport, Leaderboard and Filter backend

FastAPI + async SQLAlchemy implementation of the **Profile, Founder Passport, Leaderboard and Filter** operations in
[openapi (3).yaml](<openapi (3).yaml>), using the existing tables in
[Labx ER 1.13.puml](<Labx ER 1.13.puml>). The five routes from `LabX-Backend-main.zip` are retained.
The supplied ER remains unchanged. The OpenAPI filter options are aligned with the confirmed UI screenshots.
Roadmap, Events, and Achievements listing operations in the unified spec remain outside this backend's scope;
their dropdown choices are provided by the Filter API.

## Run on Windows

Use Python 3.10 or newer. From the `LabX-Backend` directory:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Skip virtual-environment creation when `.venv` already exists. Use `.env.example` to configure your existing
`.env` without overwriting credentials. `DATABASE_URL` takes precedence over `DB_USER`, `DB_PASSWORD`,
`DB_HOST`, `DB_PORT`, and `DB_NAME`. Use an async PostgreSQL connection; Supabase's Session pooler supports
IPv4. Copy both its host and username from **Connect**. Percent-encode passwords in connection URLs.

- Swagger: http://localhost:8080/docs
- Health: http://localhost:8080/health
- API base: http://localhost:8080/api/v1

To use the spec's example port, run:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Startup does not connect to the database, apply migrations, create tables, or seed example data.
Omit `--reload` in deployment. Configure `FRONTEND_ORIGINS` as a comma-separated list of frontend URLs.

## Structure

```text
main.py                         App initialization, router and exception-handler registration
config.py                       Environment-based application settings
database/database.py            Async database connection and session dependency
src/routes/routes.py            All route declarations and HTTP dependencies
src/controller/                 Thin HTTP handlers and response envelopes
src/service/                    Function-based business rules and transaction coordination
src/repository/                 Function-based SQL queries, persistence and owner locking
src/models/                     ER models, request/response schemas and upload value objects
src/validators/validator.py      Feature validation plus shared query and upload checks
src/utils/                      Body parsing, response mapping, errors, dates and OpenAPI helpers
migrations/                     Existing-schema compatibility checks
tests/                          Isolated unit, API, contract and database tests
```

Requests flow through **route -> controller -> service -> repository -> database**, following the supplied
folder template (`src/controller/`, `database/database.py`, and `src/validators/validator.py`). All six feature operations
use module-level controller, service and repository functions. Profile and Passport share founder access
checks, owner locking, project queries, body parsing and storage handling. ORM models are projections of
existing ER tables, not a complete schema installer. Public response schemas are separate from database models.
See [API structure and responsibilities](docs/api-structure.md) for the endpoint-to-module mapping.

## Endpoints

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/api/v1/profiles` | Owner overview: `data.profileType`, `profile_details`, `overview`, `profileAvailability` |
| GET | `/api/v1/profiles/{profile_id}` | Public view with private fields redacted; explicit selectors produce `OTHER` |
| PUT | `/api/v1/profiles` | Partial profile edit using JSON or multipart |
| GET | `/api/v1/founder-passport` | Own Passport card, saved application, evidence download links and timeline |
| POST | `/api/v1/founder-passport` | Multipart `type=draft` returns 200; `type=submit` returns 202 |
| GET | `/api/v1/leaderboard` | Global/Domain LabX and LabX Pulse, search, filters and overview KPIs |
| GET | `/api/v1/filter` | Roadmap, Leaderboard, Events and Achievements dropdown choices and shared selectors |
| GET | `/` | Original welcome message |
| GET | `/health` | Original health response; does not check the database |
| GET | `/achievements` | Original achievement listing |
| GET | `/employee-details` | Original employee listing, search, sorting and pagination |
| GET | `/employee-details/{employee_id}` | Original employee lookup |

The five legacy routes keep their original unversioned paths and `status_code/status_message/data` envelopes.
The root route retains its string response. Employee queries accept `search`, `page`, `limit` (1-100),
`sort_by` and `sort_column`; invalid queries return 400. The `employees` table is a separate legacy demo table
from the ZIP, outside the LabX ER. No additional authentication has been imposed on those legacy routes.

## Profile editing and ER boundaries

The requested ER remains unchanged. Only `display_name` (`users.name`) and avatar (`users.avatar_url`)
are editable. Username and registered email are read-only under the newer OpenAPI. Accounts must already
exist in `users`; Profile editing no longer creates accounts. Authentication/registration is outside this scope.

```json
{"profile": {"display_name": "Local Tester"}}
```

Send this as `application/json`, or send the `profile` object as a multipart JSON part. Multipart can also
include one `avatar_image` PNG/JPEG file, up to **512 KiB**. JSON supports the spec's `avatar` object with
`name`, `type`, `size`, and base64 `dataUrl`. MIME, declared size and file signature are checked.
Send `{"profile":{"avatar":null}}` as JSON to remove an avatar; omitted fields retain their values.

Bio, location, skills, interests, goals, professional background, education, banner, collaboration availability,
public email, fundraising status and links have **no storage in ER 1.13**. Edits to these fields return 422
atomically. Their response values stay null/empty. Completion and social counts remain null because no
ER-backed source/rule exists. See [contract mapping and compatibility](docs/contract-alignment.md).

## Founder Passport workflow

Send multipart form-data with a plain `type` field and optional JSON `passport_details` and `submission_details`.

- `type=draft`: partial details and optional evidence; confirmation may be false or omitted.
- `type=submit`: include `legal_name`, `contact_email`, `country`, `founder_story`,
  `submission_details={"applicant_confirmation":true}`, and at least one new or retained evidence file.
  City, linked project and portfolio URL are optional. A portfolio URL alone does not satisfy evidence requirements.

POST returns only `data.user_id`. GET returns `passport_information`, `application`, and `application_time`.
Before the first save, application status is `not_applied`, details are `{}`, and timeline is empty.
Timeline events are returned newest first. Draft and submission times are server-assigned UTC timestamps.

Drafts and submissions update the existing active record without changing its ID or application number.
PostgreSQL advisory and user-row locks serialize requests by founder. Submitted and rejected applications
can be updated; approved, issued or revoked records return 409. Multiple active records or only inactive records
also return 409 for administrative reconciliation. Historical records are never deleted or silently merged.
This API does not issue Passports or set `users.has_founder_passport`.

## Authentication and local Postman testing

With `AUTH_ENABLED=true`, Profile and Founder Passport endpoints require the LabX access token in the
`Authorization: Bearer <access_token>` header. The API verifies the token signature, expiry, and access-token
type using `JWT_SECRET_KEY`, then uses its `user_id` to load the founder from `users`. Database access needs
an appropriate role/RLS policy.

For local testing, use an **existing founder's** UUID/email:

```dotenv
APP_ENV=development
AUTH_ENABLED=false
DEV_USER_ID=11111111-1111-4111-8111-111111111111
DEV_USER_EMAIL=developer@example.org
```

The example UUID is a placeholder, not a seeded account. Unknown IDs return 404 for Profile/Passport and 401
for Leaderboard, following their respective contracts. In this mode all requests act
as that founder, tokens do not change identity, and Swagger omits bearer authentication. The server binds to
127.0.0.1. Disabling authentication requires explicit development/test mode and a configured UUID/email.
Use `APP_ENV=production` and `AUTH_ENABLED=true` when deploying.

Import [the local Postman collection](examples/LabX-Profile-Local.postman_collection.json). It includes health,
profile save/read, Passport draft/read, and submission. For submission select an evidence file in the file part.
The collection writes the sample profile name and draft details to the configured founder.

For the supplied Sriram and Deshikh accounts, use the [six-API Postman pack](examples/postman-six-apis/README.md)
or [download its ZIP](examples/LabX-Six-APIs-Postman.zip). It includes 32 read-only Profile, Founder Passport,
Leaderboard and Filter requests, two account environments, and a separate collection with 11 manual requests
for Profile edits and Passport draft/submission workflows. The guide includes the local server launch commands.

For Leaderboard, import [the read-only Postman collection](examples/LabX-Leaderboard.postman_collection.json).
It includes all four modes, search, combined stage/level filters, and two expected 400 cases. It defaults to
local no-auth mode; for authenticated testing set the collection Authorization to Bearer Token with a valid
founder access token. See [leaderboard behavior and ER mappings](docs/leaderboard.md).

For Filter, import [the read-only Postman collection](examples/LabX-Filters.postman_collection.json).
It uses Bearer `{{access_token}}`: set `access_token` locally in Postman to a signed-in founder's access
token and keep requests on **Inherit auth from parent**. Use collection **No Auth** only with an already
configured local no-auth server. A 401 means authentication must be resolved before checking filter data.
Start with `GET /api/v1/filter`; optionally send `leaderboard_scope`, repeated `domain` UUIDs, and `stage`
to narrow only the leaderboard level choices. See [filter integration and data sources](docs/filters.md).
For the older event schema, set `FILTER_EVENT_SCHEMA=legacy` and restart. This reads existing event
categories/venues and uses configured format choices, without installing the normalized event catalogs.
The default `er113` mode continues to use the ER 1.13 tables. For local no-token testing, use the separate
[Local No Auth collection](examples/LabX-Filters-Local.postman_collection.json).

## Storage

| Setting | Default bucket | Access | Limit |
| --- | --- | --- | --- |
| `PROFILE_MEDIA_BUCKET` | `profile-media` | Public | 512 KiB PNG/JPEG avatar |
| `PASSPORT_EVIDENCE_BUCKET` | `passport-evidence` | Private | PDF/PNG/JPEG, 1 MiB each; 3 files and 2 MiB total |

Configure `SUPABASE_SECRET_KEY` (or legacy `SUPABASE_SERVICE_ROLE_KEY`) on the server. Storage is required for
uploads and reading applications that contain evidence. Private evidence references are accepted only if
already attached to the authenticated founder's application. GET generates five-minute signed download links;
responses use `Cache-Control: no-store`. Original filenames are display metadata, never object paths.

Evidence metadata and workflow history use `founder_passports.application_details` JSONB; references use
`document_urls`. A failed transaction triggers best-effort cleanup of its new uploads. Older files are retained.
Unknown-size legacy evidence conservatively counts as 1 MiB per file. Body limits are 1 MiB for JSON and 4 MiB
for multipart; each multipart JSON part is limited to 64 KiB.

## Schema checks and tests

Install the existing ER 1.13 schema separately. This backend needs `users`, `domains`, `roadmaps`, `stages`,
`levels`, `level_progress`, `roadmap_details`, `mission_submissions`, `user_quests`, `achievements`,
`user_achievements`, and `founder_passports`. `python -m alembic upgrade head` checks the required columns
and records revisions; it does not create or alter application tables. No revision drops older `user_profiles`
data. Revision 0003 checks the additional existing activity columns required by Pulse. Revision 0004 checks
Filter's existing `member_types`, `roadmap_members`, `event_categories`, `event_formats`, `events`, `guilds`,
and `guild_users` tables. It reports missing dependencies without creating or seeding them.
With `FILTER_EVENT_SCHEMA=legacy`, revision 0004 checks `events.event_category` instead of the two
event catalogs and their event reference columns. No schema patch is necessary for that mode.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

Tests use an isolated in-memory SQLite database, mocked Auth/Storage, and the supplied unified YAML for response
validation. Leaderboard HTTP tests mock the repository; its SQL requires PostgreSQL. Optional PostgreSQL
coverage uses `LABX_TEST_DATABASE_URL` with a dedicated database named `labx_test_*`; Profile/Passport tests
create and remove their own schema, and leaderboard SQL tests use connection-local temporary tables. Never
point that setting at application data.
