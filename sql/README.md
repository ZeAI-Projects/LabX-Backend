# Mock Q&A schema deployment

This repository has no migration framework. The versioned deployment script is
`sql/001_mock_qa_entries.sql`. It creates `public.mock_qa_entries`, installs an
`updated_at` trigger, and inserts eight demo records. The application does not
run this script at startup.

## PostgreSQL and permissions

- Use PostgreSQL 13 or later, where `gen_random_uuid()` is built in. PostgreSQL
  12 requires `pgcrypto` to be installed. Because the table default calls
  `gen_random_uuid()` without a schema qualifier, it must resolve on the
  deployment session's `search_path`. This script does not install extensions.
- Run deployment with the designated database/schema owner or a migration role
  authorized to create the table and function, replace the function, create or
  drop the table's named trigger, and insert rows. The seed `ON CONFLICT` clause
  requires no update permission because it does not update conflicting rows.
- The application role should have `CONNECT`, `USAGE` on schema `public`, and
  `SELECT` on `public.mock_qa_entries`. It does not need schema or table DDL
  permissions for retrieval.

## Pre-deployment checks

Confirm the database target through the approved deployment configuration, take
a backup, and run these checks against that target before applying the script:

```sql
SELECT current_database() AS target_database,
       current_setting('server_version') AS server_version,
       to_regclass('public.mock_qa_entries') AS existing_table,
       to_regprocedure('gen_random_uuid()') AS uuid_generator,
       to_regprocedure(
           'public.mock_qa_entries_set_updated_at_v1()'
       ) AS qa_trigger_function;
```

The `uuid_generator` result must be non-null. On PostgreSQL 12, confirm that
the installed `pgcrypto` function is visible through this session's
`search_path`; installing the extension in a schema outside that path is not
sufficient for this unqualified default.

If the table already exists, confirm that its columns, types, nullability,
defaults, and constraints match the script. `CREATE TABLE IF NOT EXISTS` does
not reconcile an existing table:

```sql
SELECT column_name, data_type, udt_name, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'mock_qa_entries'
ORDER BY ordinal_position;
```

Check whether the table-specific trigger name already exists on the target
table, and whether the new function is already used by another table's trigger:

```sql
SELECT t.tgname, t.tgenabled, p.oid::regprocedure AS function_name,
       pg_get_triggerdef(t.oid) AS trigger_definition
FROM pg_trigger AS t
JOIN pg_proc AS p ON p.oid = t.tgfoid
WHERE t.tgrelid = to_regclass('public.mock_qa_entries')
  AND t.tgname = 'mock_qa_entries_set_updated_at'
  AND NOT t.tgisinternal;

SELECT n.nspname AS table_schema, c.relname AS table_name, t.tgname
FROM pg_trigger AS t
JOIN pg_proc AS p ON p.oid = t.tgfoid
JOIN pg_class AS c ON c.oid = t.tgrelid
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE p.oid = to_regprocedure(
        'public.mock_qa_entries_set_updated_at_v1()'
      )
  AND NOT t.tgisinternal;
```

Stop for review if the named trigger is attached to an unexpected function, or
if its full definition or enabled state differs from the intended row-level
`BEFORE UPDATE` trigger with no `WHEN`, column filter, transition tables, or
constraint properties. The script checks the function, event type, enabled
state, and these other trigger properties; it aborts rather than dropping a
customized trigger. It also aborts if the new function is used by another
table's trigger. If the new function already exists, inspect its definition
before deployment and proceed only if it is the expected mock Q&A trigger
function:

```sql
SELECT pg_get_functiondef(
    'public.mock_qa_entries_set_updated_at_v1()'::regprocedure
);
```

If an earlier deployment created
`public.set_mock_qa_entries_updated_at()`, this script does not replace or drop
that function. Inspect its definition and all trigger references before any
separate migration. A trigger left by that earlier version under the name
`mock_qa_entries_set_updated_at` will fail the current definition guard; stop
and perform a separately reviewed migration rather than removing or changing
the old function automatically.

If that old function exists, review its definition and trigger dependencies
before planning any migration:

```sql
SELECT pg_get_functiondef(
    'public.set_mock_qa_entries_updated_at()'::regprocedure
);

SELECT n.nspname AS table_schema, c.relname AS table_name, t.tgname,
       pg_get_triggerdef(t.oid) AS trigger_definition
FROM pg_trigger AS t
JOIN pg_proc AS p ON p.oid = t.tgfoid
JOIN pg_class AS c ON c.oid = t.tgrelid
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE p.oid = to_regprocedure(
        'public.set_mock_qa_entries_updated_at()'
      )
  AND NOT t.tgisinternal;
```

Inspect any existing rows with the seed ID prefix before deployment. The script
preserves these rows on conflict, so compare them with the intended seed values
and decide whether manual data reconciliation is needed:

```sql
SELECT id, question, is_active, updated_at
FROM public.mock_qa_entries
WHERE id::text LIKE 'b2c7d001-0b8d-4c41-9e84-00000000000%'
ORDER BY id;
```

Run the deployment in staging first, using a PostgreSQL version and role
configuration representative of production. Review the preflight results,
verify the staged deployment, and obtain approval before applying to production.

## PowerShell execution

The application reads `.env` through its Python settings configuration; that
does not export `DATABASE_URL` into a PowerShell process. Configure the target
through the deployment secret manager or a protected libpq service/passfile.
Prefer a `PGSERVICE` entry so credentials are not placed in command history or
printed:

```powershell
if ([string]::IsNullOrWhiteSpace($env:PGSERVICE)) {
    throw "Configure the approved PostgreSQL service before deployment."
}
psql "service=$env:PGSERVICE" -v ON_ERROR_STOP=1 -f sql/001_mock_qa_entries.sql
if ($LASTEXITCODE -ne 0) {
    throw "Mock Q&A deployment failed; inspect the transaction before retrying."
}
```

If your approved deployment process uses `DATABASE_URL` instead, set it
securely in the PowerShell process first; do not assume application `.env`
loading sets it. `psql` needs a libpq-compatible URL such as `postgresql://`;
an SQLAlchemy-only URL such as `postgresql+asyncpg://` may require a separate
psql service configuration. Never echo connection values.

## Seed and trigger verification

Verify that all eight stable seed IDs are present, that the JSONB values are
arrays, and review each row's active state. A fresh deployment should contain
eight active seed rows; existing inactive rows are intentionally left inactive
by the conflict policy.

```sql
WITH seed_ids(id) AS (
    VALUES
        ('b2c7d001-0b8d-4c41-9e84-000000000001'::uuid),
        ('b2c7d001-0b8d-4c41-9e84-000000000002'::uuid),
        ('b2c7d001-0b8d-4c41-9e84-000000000003'::uuid),
        ('b2c7d001-0b8d-4c41-9e84-000000000004'::uuid),
        ('b2c7d001-0b8d-4c41-9e84-000000000005'::uuid),
        ('b2c7d001-0b8d-4c41-9e84-000000000006'::uuid),
        ('b2c7d001-0b8d-4c41-9e84-000000000007'::uuid),
        ('b2c7d001-0b8d-4c41-9e84-000000000008'::uuid)
)
SELECT s.id, e.question, e.is_active,
       jsonb_typeof(e.keywords) AS keywords_type,
       jsonb_typeof(e.topics) AS topics_type,
       e.created_at, e.updated_at
FROM seed_ids AS s
LEFT JOIN public.mock_qa_entries AS e USING (id)
ORDER BY s.id;
```

Verify the trigger is enabled on the intended table and calls the dedicated
function:

```sql
SELECT t.tgname, t.tgenabled, p.oid::regprocedure AS function_name,
       pg_get_triggerdef(t.oid) AS trigger_definition
FROM pg_trigger AS t
JOIN pg_proc AS p ON p.oid = t.tgfoid
WHERE t.tgrelid = 'public.mock_qa_entries'::regclass
  AND t.tgname = 'mock_qa_entries_set_updated_at'
  AND NOT t.tgisinternal;

SELECT pg_get_functiondef(
    'public.mock_qa_entries_set_updated_at_v1()'::regprocedure
);
```

In staging, trigger behavior can also be smoke-tested inside a transaction by
updating one known seed row, checking the returned `updated_at`, and rolling the
transaction back.

## Reruns and rollback

Rerunning the script inserts missing seed IDs and leaves existing conflicting
rows—including inactive or user-edited rows—unchanged. It recreates the named
trigger only when its existing definition and properties exactly match the
expected enabled row-level `BEFORE UPDATE` trigger. A different function,
event, `WHEN` condition, update-column filter, enabled state, or other checked
property causes the transaction to abort without replacing that trigger. Do
not treat rerunning the script as a way to refresh customized seed content.

The script is wrapped in a transaction. With `ON_ERROR_STOP=1`, a failed run
must be treated as uncommitted; inspect the result before retrying. After a
successful commit, rollback requires restoring the pre-deployment backup or
the captured rows and function definition. Do not drop
`public.mock_qa_entries` if it existed before deployment or contains later
application data. Drop the table or dedicated function only when the deployment
record proves that object was newly created, no data depends on it, and no
other objects reference the function. Do not drop or replace the earlier
`public.set_mock_qa_entries_updated_at()` function without a separately reviewed
dependency migration.

This documentation does not connect to or modify any database.
