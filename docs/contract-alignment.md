# Contract alignment and compatibility

Sources: [ER 1.13](<../Labx ER 1.13.puml>) and [unified OpenAPI](<../openapi (3).yaml>).
The older files in `docs/contracts/` are historical references. Runtime routes and tests target the operation-level
schemas in the unified file, which also retains unused older consolidated schemas.

## Changes from the previous implementation

| Previous interface | Current interface |
| --- | --- |
| Profile and Passport nested together under `data` | `/profiles` returns Profile alone; `/founder-passport` returns Passport separately |
| `data.profile.profile_type` | `data.profileType` (`SELF`/`OTHER`) |
| `overview.kpis`, `overview.projects` | `overview.kpi`, `overview.project_progression` |
| PUT `/profiles` creates users or edits email/username | Existing founder required; username and registered email are read-only |
| PUT `/profiles` saves Passport drafts | POST `/founder-passport` with `type=draft` |
| POST Passport accepts only first-time submission | POST upserts draft/submitted/rejected applications in place, with `type=draft` or `submit` |
| POST returns full Passport details | POST returns `{user_id}`; GET loads saved details |
| Avatar limit 5 MiB | Avatar limit 512 KiB |
| Portfolio URL can satisfy submission evidence | At least one uploaded or retained file is required |

These are deliberate API changes to follow the newer operation contracts. Clients using the older response
shape or Passport request format must update. Legacy ZIP routes keep their paths and response shapes.

## ER-backed mappings and explicit limitations

- `display_name`, `user_name`, `email`, `avatar_url`, `role`, and `has_founder_passport` map to `users`.
  Only display name and avatar are editable. Other requested editor fields have no ER columns and return 422.
- KPIs use active founder-owned roadmaps, AI-approved active mission submissions, active achievement awards,
  and `users.labx_points`. Profile completion and follower/following counts are null.
- Project progression shows the two newest active owned roadmaps. Stage/level uses active `level_progress`:
  an in-progress level takes precedence, otherwise the furthest completed stage/level. With no such progress,
  stage is an empty string and level is zero; this avoids inventing progression data.
- Progress percentage is rounded `100 * approved assigned missions / active assigned missions`, using
  `roadmap_details` and active approved `mission_submissions`. No assignments means zero. Unassigned or
  inactive submissions do not inflate progress. KPI completed missions remains the user's total approved submissions.
- Existing conservative public access remains: another profile exposes identity and the issued-Passport flag,
  with email, KPIs, projects, achievements, and application details redacted. An explicit `profile_id` uses the
  public `OTHER` view, including when it equals the caller's ID, as the new schema describes.
- Passport form values, upload metadata and timeline live in existing `application_details` JSONB. File keys
  live in `document_urls`. No extension tables or additional ER columns are created.
- ER application status maps `DRAFT -> draft`, `PENDING -> submitted`, `APPROVED -> approved`,
  `REJECTED -> rejected`, `REVOKED -> renewal_due` (non-issued). PENDING records with a reviewer or interview
  timestamps map to `under_review`, `interview_scheduled`, or `interview_complete`. The ER does not independently
  represent `more_info` or `eligible`, so the API does not fabricate those states.
- `passport_number` stays null because ER 1.13 has no issued passport-number field. `application_number` is the
  application cycle, not a passport number. Issuance requires both `is_issued` and APPROVED status.
- The spec's one-record workflow is enforced by application locking and upserting. The ER allows multiple cycles;
  the backend preserves historical rows and refuses ambiguous active records instead of deleting them or imposing
  an incompatible uniqueness migration. Approved, issued and revoked records require administrative review.
- Supabase signed URLs are generated only after the owner-only application lookup. URLs are not stored in JSONB.
  The [Storage REST signing contract](https://supabase.com/docs/reference/self-hosting-storage/generate-a-presigned-url-to-retrieve-an-object)
  is mocked in integration tests; live Auth, Storage and deployment database access are not exercised by default.

Generated `/docs` describes the implemented ER-supported request subset. The supplied YAML and ER remain intact.

## Leaderboard

The single `GET /api/v1/leaderboard` operation now supports Global/Domain LabX and LabX Pulse using the
same application structure and authentication. Its string-status envelope, filtered KPI omission, query
validation and ranking rules follow the unified operation. See [leaderboard mappings and conventions](leaderboard.md).
