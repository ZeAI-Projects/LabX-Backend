CREATE TABLE IF NOT EXISTS event_categories (
    id UUID PRIMARY KEY,
    name VARCHAR(60) NOT NULL UNIQUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS event_formats (
    id UUID PRIMARY KEY,
    name VARCHAR(60) NOT NULL UNIQUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

ALTER TABLE events
    ADD COLUMN IF NOT EXISTS event_category_id UUID,
    ADD COLUMN IF NOT EXISTS event_format_id UUID,
    ADD COLUMN IF NOT EXISTS eligibility VARCHAR(100),
    ADD COLUMN IF NOT EXISTS fee_type VARCHAR(30),
    ADD COLUMN IF NOT EXISTS fee_amount NUMERIC(12, 2),
    ADD COLUMN IF NOT EXISTS has_prizes BOOLEAN,
    ADD COLUMN IF NOT EXISTS has_benefits BOOLEAN,
    ADD COLUMN IF NOT EXISTS is_sponsored BOOLEAN,
    ADD COLUMN IF NOT EXISTS timezone VARCHAR(50),
    ADD COLUMN IF NOT EXISTS starts_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS ends_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS registration_deadline TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS venue TEXT,
    ADD COLUMN IF NOT EXISTS event_link_url VARCHAR(500),
    ADD COLUMN IF NOT EXISTS capacity INTEGER;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'fk_events_event_category'
          AND conrelid = 'public.events'::regclass
    ) THEN
        ALTER TABLE events
            ADD CONSTRAINT fk_events_event_category
            FOREIGN KEY (event_category_id) REFERENCES event_categories(id);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'fk_events_event_format'
          AND conrelid = 'public.events'::regclass
    ) THEN
        ALTER TABLE events
            ADD CONSTRAINT fk_events_event_format
            FOREIGN KEY (event_format_id) REFERENCES event_formats(id);
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS saved_events (
    id UUID PRIMARY KEY,
    event_id UUID NOT NULL REFERENCES events(id),
    user_id UUID NOT NULL REFERENCES users(id),
    saved_at TIMESTAMPTZ NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_saved_event
    ON saved_events(event_id, user_id);
