-- Add the ER 1.13 catalog tables and event foreign keys required by GET /filter.
-- Run only after the database owner approves this shared schema change.
-- This narrow repair requires an EMPTY legacy events table and both catalogs absent.
-- It is atomic, inserts no sample/catalog data, and fails safely on a rerun.
-- Existing event_category and all other legacy columns are preserved.
-- Future event inserts must supply a valid event_category_id as required by ER 1.13,
-- as well as any legacy required columns until the Events writer is upgraded.

DO $install_event_filters$
BEGIN
    LOCK TABLE public.events IN ACCESS EXCLUSIVE MODE;
    IF EXISTS (SELECT 1 FROM public.events) THEN
        RAISE EXCEPTION 'Event filter repair requires an empty events table; review a backfill first.';
    END IF;

    CREATE TABLE public.event_categories (
        id UUID PRIMARY KEY NOT NULL,
        category_name VARCHAR(100) UNIQUE NOT NULL,
        description TEXT NULL,
        display_order SMALLINT NOT NULL CHECK (display_order > 0),
        is_active BOOLEAN DEFAULT TRUE NOT NULL,
        created_at TIMESTAMP NOT NULL,
        created_by UUID NULL,
        modified_at TIMESTAMP NULL,
        modified_by UUID NULL
    );

    CREATE TABLE public.event_formats (
        id UUID PRIMARY KEY NOT NULL,
        format_name VARCHAR(100) UNIQUE NOT NULL,
        description TEXT NULL,
        display_order SMALLINT NOT NULL CHECK (display_order > 0),
        is_active BOOLEAN DEFAULT TRUE NOT NULL,
        created_at TIMESTAMP NOT NULL,
        created_by UUID NULL,
        modified_at TIMESTAMP NULL,
        modified_by UUID NULL
    );

    ALTER TABLE public.events
        ADD COLUMN event_category_id UUID NOT NULL REFERENCES public.event_categories(id),
        ADD COLUMN event_format_id UUID NULL REFERENCES public.event_formats(id);

    ALTER TABLE public.event_categories ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.event_formats ENABLE ROW LEVEL SECURITY;
END
$install_event_filters$;
