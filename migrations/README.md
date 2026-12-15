# Events schema status

The implementation is code-aligned with the existing Events module.

`20261214_events_alignment.sql` contains proposed DDL for category and format
foreign keys and lookup tables, nullable event contract fields, timezone-aware
schedule fields, and the user-specific `saved_events` table with uniqueness on
`(event_id, user_id)`.

The migration has not been applied to the database by this task. Apply it only
after the database owner confirms the current ERD and existing schema.

Participation, reminder preferences, and available-place calculations remain
deferred because no verified source was found in the existing database/module:

- `participation_records_count` is returned as `null`
- reminder preference storage is not created or exposed
- `available_places` is returned as `null`; registration does not alter capacity
