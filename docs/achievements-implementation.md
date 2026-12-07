# LabX Achievements API

## Status

The HTTP/API, service, and reflected database-access layers are implemented.
Live Supabase access is currently blocked because the configured `DB_HOST`
resolves to localhost and authentication fails. No live table metadata has
been verified. Founder authentication and activity-based progress remain
integration blockers; the default progress provider fails closed rather than
inventing values.

## Architecture

`src/routes/achievements_routes.py` exposes the router registered by the
existing `src/routes/routes.py`. The router applies the `/api/v1/achievements`
prefix and calls `src/controllers/achievements_controller.py`. The controller
uses `src/service/achievements_service.py` for business rules, and the service
uses `src/repository/achievements_repository.py` for all database reads.

The repository reflects existing `public.achievements` and
`public.user_achievements` tables at request time. It does not create tables,
write records, or assume foreign-key declarations. It checks the required
columns before issuing read-only selects.

## Endpoints

### `GET /api/v1/achievements`

Query parameters follow the attached Swagger:

- `status`: `Earned` or `Unearned`
- `search`: substring search over achievement name and description
- `category`: one of the six Swagger categories
- `sort`: `highest_progress`, `name_asc`, `recently_earned`, or `name_desc`
- `page`: positive integer, default `1`
- `limit`: positive integer, default `10`

KPI values are computed across all active achievements visible to the founder:
LabX points sum the reward points for earned achievements; earned and unearned
counts are derived from active achievement records and active award relations.
Pagination totals reflect the filtered result set.

### `GET /api/v1/achievements/{achievement_uuid}`

Accepts a UUID and returns only active achievements. Earned state and earned
time are sourced from the authenticated founder's active
`user_achievements` relation. An unavailable achievement returns the Swagger
404 envelope.

Success envelopes use `status`, `msg`, `data`, `request_id`, and `timestamp`.
Error envelopes use the Swagger error fields. Invalid query/path values are
translated to 400. Missing founder context returns 401. The 429 response is
documented but requires an existing rate-limiting middleware to be wired.

## Database Mapping

The user-provided table fields mapped are:

- `public.achievements`: `id`, `achievement_name`, `description`, `criteria`,
  `reward_points`, `is_active`
- `public.user_achievements`: `user_id`, `achievement_id`, `awarded_at`,
  `is_active`

`created_at`, `created_by`, `modified_at`, and `modified_by` are not needed by
these read-only APIs and are not selected. The actual SQL types, constraints,
foreign keys, and schema have not been verified because the configured database
connection is unavailable.

### Expected `criteria` JSONB mapping (unverified)

The response requires values absent from the listed table columns. The
implementation currently expects a JSON object containing:

```json
{
  "category": "Events",
  "achievement_requirement": "Attend 10 events",
  "target_progress": 10,
  "progress_unit": "participation records"
}
```

This shape is a provisional integration contract, not a verified database
fact. The actual JSONB values must be inspected before deployment and mapped
without changing source records.

`current_progress` is not read from `criteria` or fabricated. A
`ProgressProvider` interface is injected through `get_achievements_service`.
The default provider raises a controlled data-unavailable error until actual
activity tables and calculation rules are verified and implemented. The
percentage is then `min(current_progress / target_progress * 100, 100)`.

## Authentication Integration

No authentication dependency exists in the inspected repository. The
`get_authenticated_founder_id` dependency reads a UUID from
`request.state.founder_id`, which must be populated by the existing LabX
authentication middleware/dependency. Without it, requests fail closed with
the documented 401 shape. This seam does not accept a client-supplied founder
UUID or hardcode an identity.

## Tests

`tests/test_achievements_api.py` uses a fake repository and progress provider.
It covers response envelope and KPI, status/category/search filters, sorting,
pagination, details, 404, invalid query/path values, missing authentication,
repository failures, empty result sets, and the unavailable-progress guard.
These tests do not connect to Supabase.

Run using:

```powershell
.\venv\Scripts\python.exe -m pytest -q
```

## Pending Before Live Integration

1. Configure the real Supabase host/pooler values in the existing `.env`;
   credentials and host were not changed by this implementation. If the
   configured PostgreSQL endpoint requires TLS, set the optional
   `DB_SSLMODE` environment variable (for example `require`).
2. Verify actual columns, SQL types, foreign keys, and representative criteria
   JSONB records through read-only metadata/data queries.
3. Implement and test a bulk activity-based progress provider to avoid
   per-achievement database round trips.
4. Wire `request.state.founder_id` to the existing authentication mechanism.
5. Connect an existing rate limiter if 429 behavior is required.
6. Run read-only database integration tests and validate against live records.
