# LabX Profile backend

FastAPI + SQLAlchemy async backend implementing the supplied [Profile Swagger](docs/contracts/profile.yaml)
and [LabX ER diagram](<docs/contracts/Labx ER 1.11.puml>). Existing employee and achievement routes remain available.

## Run on Windows

Use Python 3.10 or newer. From PowerShell:

```powershell
cd C:\projects-zeai\LabX_Profile_Backend\LabX-Backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If `.venv` already exists, skip its creation. Edit your existing `.env` using `.env.example` as a guide;
do not overwrite existing credentials. The application accepts either `DATABASE_URL` or the existing
`DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, and `DB_NAME` settings. A supplied `DATABASE_URL` takes precedence.

```dotenv
DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST:5432/DATABASE
SUPABASE_URL=https://YOUR_PROJECT.supabase.co
SUPABASE_PUBLISHABLE_KEY=YOUR_PUBLISHABLE_KEY
SUPABASE_SECRET_KEY=YOUR_SERVER_SECRET_KEY
FRONTEND_ORIGINS=http://localhost:3000,http://localhost:5173
```

Percent-encode special characters in a URL password, or use separate `DB_*` settings to avoid manual encoding.
For a local network without IPv6, copy the **Session pooler** connection from Supabase **Connect**
(port 5432). Copy both its host and username; they differ from the direct database connection.
Use the project root for `SUPABASE_URL`, without a `/rest/v1/` suffix. Restart the backend after changing `.env`.
A legacy `SUPABASE_SERVICE_ROLE_KEY` can replace `SUPABASE_SECRET_KEY`. Storage credentials are needed only
for uploads. Auth settings are needed when `AUTH_ENABLED=true`. Missing auth/storage configuration returns
503; the health and documentation routes can still start.

The database must contain the existing ER foundation: `users`, `domains`, `roadmaps`, `founder_passports`,
`achievements`, `user_achievements`, and `mission_submissions`, including their ER constraints and dependencies.
Profile data is stored directly in **`users`** and read from its existing ER relationships. No `profiles` or
`user_profiles` table is required, queried or created. The backend does not add columns to the ER, create the
rest of LabX, or import illustrative Swagger data.
Use a database role permitted to access the existing tables; the backend connection needs
RLS bypass or an appropriate database policy. Never send database credentials to the browser.

```powershell
.\.venv\Scripts\python.exe main.py
```

- Swagger UI: http://localhost:8080/docs
- Health: http://localhost:8080/health
- Profile API base: http://localhost:8080/api/v1

The source YAML uses port 8000 as an example. To use that address:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

The server does not apply migrations on startup. Omit `--reload` in deployment.

The retained Alembic revision is now an optional ER compatibility check: `python -m alembic upgrade head`
validates the existing schema and records the revision without adding or changing application tables.
Its identifier is retained for databases that recorded the earlier revision. If the old implementation already
created `user_profiles`, its data is left untouched and unused; neither upgrade nor downgrade drops it.

## Local Postman testing without authentication

For a ready-made first test, import [LabX-Profile-Local.postman_collection.json](examples/LabX-Profile-Local.postman_collection.json)
into Postman. Open its three numbered requests and click **Send** in order: check the server, save the test
profile, then read it back. URLs, No Auth, form-data and JSON are already configured. Each request has response
checks in **Test Results**. Request 2 saves the test name/username to your configured development user.

Set these values in your local `.env` and restart the server:

```dotenv
APP_ENV=development
AUTH_ENABLED=false
DEV_USER_ID=11111111-1111-4111-8111-111111111111
DEV_USER_EMAIL=developer@example.org
```

In Postman, choose **Authorization → No Auth**. The same URLs and request bodies work without a token.
All requests act as the configured `DEV_USER_ID`; incoming tokens do not change that identity. Use an existing
founder's UUID/email to test their roadmaps, or create the configured test profile with PUT first. GET returns
404 until that user exists. The local identity is treated as email-verified for profile creation and submission.
No Supabase Auth settings are needed in this mode; the existing ER database must still be configured, and
file uploads still need Storage settings. Other founders' profiles remain redacted.

`python main.py` binds to `127.0.0.1` in this mode. Authentication is enabled by default; disabling it requires
`APP_ENV=development` or `test` and an explicit UUID/email. Use `APP_ENV=production` and `AUTH_ENABLED=true`
when deploying. Swagger also removes its token requirement while local no-auth mode is enabled.

## Endpoints

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/api/v1/profiles` | Current founder's profile and passport in separate `data` objects |
| GET | `/api/v1/profiles?profile_id=<user UUID>` | Another founder's redacted profile and public passport preview |
| PUT | `/api/v1/profiles` | Create/update profile and/or save a passport draft using multipart JSON parts |
| POST | `/api/v1/founder-passport` | Submit a completed first-time application; returns 202 |

With `AUTH_ENABLED=true`, every profile request requires `Authorization: Bearer <Supabase access token>`. In Swagger, select **Authorize**
and paste an access token obtained through your frontend/Supabase Auth. This backend verifies it with
Supabase Auth; it does not provide a login endpoint. Supabase user IDs must match `users.id`.

PUT accepts `profile` and/or `founder_passport` JSON parts, an optional `avatar_image` file,
and repeated `evidence_files` parts. JSON may be text or an `application/json` file/Blob.
POST accepts `passport_details`, `submission_details`, and optional `evidence_files`.

Profile fields are limited to the existing `users` columns:

| Request/response field | ER source | Editing |
| --- | --- | --- |
| `display_name` | `users.name` | Editable |
| `user_name` | `users.username` | Editable, unique |
| `email` | `users.email` | Must match the configured/verified identity |
| `avatar_image` upload / `avatar_url` response | `users.avatar_url` | Upload an image with a `profile` JSON part |
| `user_uuid`, `role`, `has_founder_passport` | `users.id`, `users.role`, `users.has_founder_passport` | Server-managed |

Example `profile` text part for Postman (Body -> form-data):

```json
{"display_name": "Local Tester", "user_name": "local.tester"}
```

The original Swagger also describes fields missing from the ER: bio, location, skills, interests, goals,
education, professional background, collaboration availability, social links, portfolios and banner.
Their response keys remain present with null/empty values for compatibility, and `profile_completion_percent`
is null because no ER-backed completion rule exists. Attempts to edit these fields or upload `banner_image`
return 422 with an explanation; they are never silently accepted or stored in unrelated tables.
The live `/docs` request schema shows the supported fields. The source files in `docs/contracts` are preserved
as supplied; this ER-aligned restriction follows the later requirement to use `users` and its relationships.

From the repository folder, after setting `$token` to a real access token:

```powershell
curl.exe http://localhost:8080/api/v1/profiles --header "Authorization: Bearer $token"

curl.exe --request PUT http://localhost:8080/api/v1/profiles `
  --header "Authorization: Bearer $token" `
  --form 'profile=<examples/profile-update.json;type=application/json' `
  --form 'founder_passport=<examples/passport-draft.json;type=application/json'

curl.exe --request POST http://localhost:8080/api/v1/founder-passport `
  --header "Authorization: Bearer $token" `
  --form 'passport_details=<examples/passport-application.json;type=application/json' `
  --form 'submission_details=<examples/passport-confirmation.json;type=application/json'
```

Edit the example values first. The initial PUT for an account absent from `users` needs `display_name` and
`user_name`; email comes from verified authentication. To attach evidence, add
`--form 'evidence_files=@C:\path\evidence.pdf;type=application/pdf'`.

## Storage setup

Create buckets in the same Supabase project, or configure their names in `.env`:

| Setting | Default bucket | Visibility | Per-file limit |
| --- | --- | --- | --- |
| `PROFILE_MEDIA_BUCKET` | `profile-media` | Public | 5 MiB, JPEG/PNG |
| `PASSPORT_EVIDENCE_BUCKET` | `passport-evidence` | Private | 1 MiB, PDF/PNG/JPEG |

Evidence is limited to three retained files and 2 MiB combined for files uploaded through this API.
The multipart request is capped at 13 MiB, with JSON parts capped at 64 KiB. Content types and file signatures
are checked; filenames never become storage paths. Keep evidence private and restrict direct client access
with Storage policies. The server storage key must never reach the frontend.

Avatar responses contain public URLs. Evidence responses contain opaque `user-id/generated-id.ext`
references, not download URLs. Only references already attached to the caller's passport may be reused.
Reviewer download endpoints are outside the supplied contract. New uploads are deleted on failed transactions
on a best-effort basis; cleanup failures are logged. Superseded files are retained for audit/review.

## Mapping and explicit policy decisions

The Swagger flags access, mutability, completion and eligibility rules as unconfirmed. Implemented rules:

- **Projects use founder-owned roadmaps**, as requested. IDs, names and descriptions come from `roadmaps`;
  domains come from `domains`. Only active owned roadmaps qualify; membership alone does not.
  Project status is `ACTIVE` because the ER has no other project lifecycle field. `project_progression` contains
  project summaries without stages, levels, missions or ranks.
- Completed missions count active, AI-approved `mission_submissions`. Badges come from `user_achievements`
  joined to `achievements`; points come from `users.labx_points`. Social counts are `null` because the ER
  defines no follower/following source.
- The profile is the `users` record. All supported profile edits update `users` directly. No extension table
  or additional ER columns are used. Unsupported Swagger response fields remain null/empty.
- Only active founders may use this contract. A verified auth email is required for account creation and
  submission. External viewers receive basic identity and issuance preview; contact details, profile overview,
  draft/application fields, evidence, review data and timelines are redacted.
- Email changes must match the caller's verified Supabase email. Change and verify it through Supabase first.
  Usernames are editable/unique and accept letters, digits, dots, underscores and hyphens.
- Omitted fields, objects and files are preserved. Editable user text fields cannot be null. Null passport details
  objects are ignored. If both draft objects supply the same field, `draft_details` wins.
- PUT saves application 1 in `DRAFT`; it never submits. Four equal completion sections cover identity/contact/
  location, founder story, evidence, and confirmed submission. A ready unsubmitted draft is 75%.
- POST merges supplied fields with a saved draft. Legal name, contact email, city, country, founder story,
  and either a portfolio URL or uploaded evidence are required. `submission_details.applicant_confirmation`
  must be boolean `true`. A linked project is optional; supplied IDs must be active founder-owned roadmaps.
- POST saves `PENDING` for review and returns `SUBMITTED`. It does not grant issuance. No reviewer service or
  notification provider exists in this repository; the existing reviewer process must consume `PENDING` rows.
- Submitted/rejected/revoked or historical applications cannot be reopened through this first-time endpoint.
  Profile-only edits remain allowed. PostgreSQL advisory/row locks serialize writes, supported by the ER's
  unique constraint on `(user_id, application_number)`.
- Passport fields stay in `application_details` JSONB; evidence references stay in `document_urls`. Private
  `_workflow` JSON metadata stores timeline, submission time and evidence sizes. Review fields come from the ER.
  Legacy applications without workflow metadata retain null submission timestamps and empty timelines.
- Profile completion is null. Passport completion still uses its application fields stored in the ER's
  `founder_passports.application_details` JSONB.

Policy is implemented in `src/service/profile_service.py` and `src/service/profile_views.py`.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -B -m pytest -q
```

Default tests use in-memory SQLite with mocked auth/storage HTTP boundaries and never use `DATABASE_URL`.
For native PostgreSQL enum, schema compatibility and concurrency tests, create a dedicated database named `labx_test_*`:

```powershell
$env:LABX_TEST_DATABASE_URL = 'postgresql+asyncpg://postgres:PASSWORD@localhost:5432/labx_test_profile'
.\.venv\Scripts\python.exe -B -m pytest -q
Remove-Item Env:LABX_TEST_DATABASE_URL
```

Tests create and remove uniquely named schemas only in that database. Test ER projections are not a substitute
for the complete production schema. Tests cover contract responses, partial updates, privacy/ownership,
validation, persistence, upload rollback, auth failures and duplicate submissions.

Implementation references: [Supabase user verification](https://supabase.com/docs/reference/python/auth-getuser),
[FastAPI multipart requests](https://fastapi.tiangolo.com/tutorial/request-forms-and-files/), and
[SQLAlchemy type handling](https://docs.sqlalchemy.org/en/20/core/type_api.html#sqlalchemy.types.TypeEngine.render_bind_cast).
