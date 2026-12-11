# Events schema status

No database migration has been applied.

The following confirmed extension is proposed only:

- `saved_events`
  - `id`: UUID primary key
  - `event_id`: UUID foreign key to `events.id`
  - `user_id`: UUID foreign key to `users.id`
  - `saved_at`: UTC timezone-aware timestamp
  - unique constraint on `(event_id, user_id)`

Apply this migration only after an ER and database owner approves it.
