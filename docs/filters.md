# Filter API integration

`GET http://localhost:8080/api/v1/filter`

The endpoint uses the existing `routes -> controllers -> service -> repository`
structure, shared database session, Supabase/development authentication, request
IDs, and no-store response headers. It implements the unified `/filter` contract
with choices confirmed in the Roadmap, Leaderboard, Events, and Achievements
screenshots. [Screenshot notes](filter-api-requirements.md) preserve the evidence.

## Requests and responses

| Query parameter | Behavior |
| --- | --- |
| `user_uuid` | Optional roadmap selector; must match the authenticated founder. Omit it to return empty roadmap/project/founder lists without querying roadmaps. |
| `leaderboard_scope` | `global` (default) or `domain`. |
| `domain` | Repeat for multiple existing active domain UUIDs. Applies in either scope, independently of user or roadmap ownership. |
| `stage` | Optional Discover, Validate, Build, Launch, or Grow. |

```text
GET /api/v1/filter
GET /api/v1/filter?user_uuid=<authenticated-founder-uuid>
GET /api/v1/filter?leaderboard_scope=domain
GET /api/v1/filter?leaderboard_scope=domain&stage=Build
GET /api/v1/filter?domain=<active-domain-uuid>&domain=<another-active-domain-uuid>
```

Success uses `status: "success"`, message, data, request_id, and a UTC timestamp.
Scope/domain/stage change only `data.leaderboard.levels`. Every other option list
continues to return its full permitted choices. Values are stable identifiers;
labels are display text. Frontends supply All/Any/Clear choices and omit the
corresponding listing filter when selected. Search text and calendar dates are
listing inputs, not values returned by this endpoint.

Malformed UUIDs, unknown parameters, repeated scalar parameters, duplicate domain
IDs, nonexistent/inactive domains, and mismatched user_uuid return 400. Missing/invalid
authentication and unknown, inactive, or non-founder accounts return 401. Database
or authentication-provider outages return a sanitized 500, never an empty success.
Error bodies use the contract's structured `error.code` and `error.details` fields.

The route resolves authentication and the database session, then calls the controller
with named arguments, following the `feature-authentication` route pattern. The
controller parses and validates the query payload with `FilterQuery` before calling
the service. It also checks the optional user selector against the authenticated
identity. The service validates domain existence against
one catalog read, reused for both domain response lists and leaderboard choices.
Event and leaderboard option builders are reusable service functions. Queries on
the shared database session run sequentially.

## Data sources and boundaries

| Response group | Source / rule |
| --- | --- |
| `roadmap`, `projects` | With `user_uuid`: active owned or actively joined roadmaps, with active founder owners and active domains. Without it: empty lists, with no roadmap lookup. |
| `domains` | All active domain catalog entries, sorted by name then ID, including domains without any roadmap. No user lookup or assessment restriction determines this list. |
| `founders` | Distinct owners of the selected user's accessible roadmaps; empty without `user_uuid`. |
| `role` | Active `member_types`, using existing UUIDs. |
| `my_roadmap_status` | The five configured screenshot choices, in screen order. |
| `joined_member_status` | Approved when `user_uuid` is supplied and an active membership exists, otherwise empty. |
| `sent_request_status` | Empty: ER 1.13 has no sent join-request relation. |
| `stages`, `levels` | Complete active catalogs; levels with inactive stages are excluded. UUIDs are preserved. |
| `leaderboard.domains` | The same complete active domain catalog, using value/label fields. |
| `leaderboard.stages` | Active catalog stages whose names are accepted by the leaderboard query. |
| `leaderboard.levels` | Distinct ascending current roadmap levels in the chosen population/stage. |
| `events.categories`, `events.formats` | ER mode: active catalogs ordered by display_order. Legacy mode: visible event_category values and configured format choices. |
| `events.locations` | Distinct nonblank exact `events.venue` values from active PUBLISHED events with active category/format. |
| Remaining Events choices | Confirmed fixed sort, eligibility, fee, benefits, and sponsorship options. |
| Achievements choices | Two contract statuses, six categories, and four screenshot sort choices. |
| Profile choices | Existing contract collaboration and fundraising value/label mappings. |

Leaderboard progression uses the same precedence as the existing leaderboard:
in-progress before completed, then highest stage/level within each roadmap.
Locked/inactive progression and inactive founders/domains/roadmaps are excluded.
All matching current roadmap levels remain selectable, including another roadmap
of the same founder: choosing a level can change their displayed roadmap. Empty
catalog returns no levels. With no explicit domain selection, both scopes use
the active domain catalog, regardless of the caller's roadmaps or assessment.
No fixed maximum of five levels or fifteen domains is imposed.

These are catalog options. The separate `GET /api/v1/leaderboard` listing still
enforces its existing assessed-domain eligibility rules; returning a domain here
does not change that listing's access policy.

Event location visibility includes unscoped events, active public guild events,
and private guild events for approved active non-removed members. Draft/inactive
events and private guild locations inaccessible to the caller are excluded. The
ER has no city column: a venue such as `Chennai` remains `Chennai`, while a venue
such as `Conference Hall, Chennai` remains that exact string. City-only filtering
requires a separate schema decision; this endpoint does not guess cities.

Roadmap statuses are option definitions, not computed project state. ER 1.13 lacks
a roadmap lifecycle status, so listing-state persistence and backfill are not
invented by this read endpoint. The sent-request field is retained for response
compatibility but has no data source. Existing Profile writes also retain their
current supported fields; returning profile choices does not add persistence.

The Events option values are `eligible_for_my_role`, `Free`/`Paid`,
`with_prizes_or_benefits`, `sponsored`/`not_sponsored`, and
`soonest_first`/`latest_first`. The aligned listing contract defines role matching
as ALL or the authenticated role, benefits as `has_prizes OR has_benefits`, and
sponsorship as true/false. This change supplies those options; it does not add the
separate Events, Roadmap, or Achievements listing implementations.

## Schema and verification

No application tables, columns, or sample records are created. The ORM classes
project ER tables; the legacy reader uses a separate Core projection of existing
columns. Compatibility revision `0004_filter_compatibility` verifies dependencies
for the configured event schema, without application DDL. A missing dependency
in the selected mode is an error, not an empty catalog. No shared database is
modified by the implementation or tests.

Import [LabX-Filters.postman_collection.json](../examples/LabX-Filters.postman_collection.json).
The collection uses Bearer `{{access_token}}` authorization. Set `access_token`
in your local Postman environment to the access token from a signed-in active
founder, and leave each request on **Inherit auth from parent**. Use an access
token, not a Supabase project API key or refresh token. The exported collection
contains no token.

If the response is 401, authentication has not succeeded; the API correctly
returns an error envelope without `data`. The collection reports the authentication
failure and skips success-data assertions, avoiding cascading undefined-field
errors. After authentication, query shape errors (including malformed UUIDs and
repeated scalar parameters) are rejected inside the controller before the filter
service performs data lookups. Domain existence and user matching checks also
require an authenticated request.

Only when the server is already configured with `APP_ENV=development` or `test`,
`AUTH_ENABLED=false`, and an existing `DEV_USER_ID`/`DEV_USER_EMAIL` should you
select collection **No Auth** instead. Changing Postman authorization does not
change the server's authentication mode.

For local testing without an access token, import the separate
[LabX-Filters-Local.postman_collection.json](../examples/LabX-Filters-Local.postman_collection.json).
It uses No Auth and the configured development founder on the loopback server at
`http://127.0.0.1:8080`. Production defaults and the Bearer collection are retained.

### Compatibility without a schema change

The configured database was found to have an empty legacy `events` table with
`event_category` text, but no `event_categories`, `event_formats`,
`event_category_id`, or `event_format_id`. Set the following server configuration
and restart to use the existing schema directly:

```dotenv
FILTER_EVENT_SCHEMA=legacy
```

Legacy mode reads distinct nonblank `event_category` and `venue` values from
visible active PUBLISHED events. The same guild access checks apply to both
categories and locations. Exact stored values are preserved. With no events,
both lists are empty. Formats are the confirmed configured choices Online,
In person, and Hybrid; the old schema does not persist a format per event.
Other filter groups are unchanged. This option is server-side and cannot be
selected through request query parameters. It does not affect authentication.

The default `FILTER_EVENT_SCHEMA=er113` retains normalized catalog reads. There
is no automatic fallback on database errors: select the mode that matches the
deployment. Full event listing/filtering and format persistence are separate
work; returning these dropdown choices does not implement those operations.

### Optional legacy event schema repair

The compatibility mode above does not require this patch. It remains an optional
upgrade path, prepared but not applied to the shared database.

The prepared [event filter schema patch](../scripts/sql/install_missing_er113_event_filters.sql)
creates the two exact ER catalog tables and adds the two event foreign keys. It
preserves the legacy category column, enables RLS on the new tables, and inserts
no records. It locks the events table during the atomic change and refuses to run
if events exist, a catalog exists, or a target column already exists. PostgreSQL
tests cover constraints, RLS, rollback, repeat execution, and the real filter query.

Applying this patch requires database-owner approval because it changes the shared
schema. Future event writers must supply a valid `event_category_id` and continue
supplying any required legacy columns. This narrow patch only adds the fields
needed by the Filter API; it does not implement the separate Events module or
populate its catalogs. This file being present does not mean the patch was applied.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_filters.py -q
.\.venv\Scripts\python.exe -m ruff check .
```

Tests exercise the real service/repository against isolated SQLite or the optional
`LABX_TEST_DATABASE_URL` PostgreSQL database named `labx_test_*`. PostgreSQL coverage
also compares every selectable level against the existing leaderboard query and
checks native enum compatibility. Tests never use the application DATABASE_URL.
