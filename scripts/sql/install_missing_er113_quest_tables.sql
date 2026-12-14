-- One-time repair for an ER 1.13 database missing BOTH quest tables.
-- Run only after the database owner approves creating these two tables.
-- This statement is atomic and fails if either table already exists.
-- Existing tables, rows and privileges are not changed. No sample data is inserted.
-- RLS protects the new public tables until their client-access policies are defined.

DO $install_quest_tables$
BEGIN
    CREATE TABLE public.quests (
        id UUID PRIMARY KEY NOT NULL,
        name VARCHAR(150) NOT NULL,
        reward INT NOT NULL,
        duration VARCHAR(100) NOT NULL,
        is_active BOOLEAN DEFAULT TRUE NOT NULL,
        created_at TIMESTAMP NOT NULL,
        created_by UUID NULL,
        modified_at TIMESTAMP NULL,
        modified_by UUID NULL
    );

    CREATE TABLE public.user_quests (
        id UUID PRIMARY KEY NOT NULL,
        quest_uuid UUID NOT NULL REFERENCES public.quests(id),
        user_uuid UUID NOT NULL REFERENCES public.users(id),
        user_quest_description TEXT NULL,
        is_active BOOLEAN DEFAULT TRUE NOT NULL,
        created_at TIMESTAMP NOT NULL,
        created_by UUID NULL,
        modified_at TIMESTAMP NULL,
        modified_by UUID NULL
    );

    ALTER TABLE public.quests ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.user_quests ENABLE ROW LEVEL SECURITY;
END
$install_quest_tables$;
