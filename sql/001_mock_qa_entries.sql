-- Version 001: create and seed the reusable mock Q&A dataset.
-- Apply manually to the intended PostgreSQL database; do not run at app startup.

BEGIN;

CREATE TABLE IF NOT EXISTS public.mock_qa_entries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    keywords JSONB NOT NULL DEFAULT '[]'::jsonb,
    topics JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

DO $$
DECLARE
    existing_function OID;
    target_table OID := to_regclass('public.mock_qa_entries')::OID;
BEGIN
    SELECT to_regprocedure(
        'public.mock_qa_entries_set_updated_at_v1()'
    )::OID
    INTO existing_function;

    IF existing_function IS NOT NULL AND EXISTS (
        SELECT 1
        FROM pg_trigger
        WHERE tgfoid = existing_function
          AND NOT tgisinternal
          AND (
              tgrelid <> target_table
              OR tgname <> 'mock_qa_entries_set_updated_at'
          )
    ) THEN
        RAISE EXCEPTION
            'mock_qa_entries_set_updated_at_v1() is used by another trigger';
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.mock_qa_entries_set_updated_at_v1()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DO $$
DECLARE
    existing_trigger_oid OID;
    expected_trigger_function OID :=
        'public.mock_qa_entries_set_updated_at_v1()'::regprocedure::OID;
BEGIN
    SELECT oid
    INTO existing_trigger_oid
    FROM pg_trigger
    WHERE tgrelid = 'public.mock_qa_entries'::regclass
      AND tgname = 'mock_qa_entries_set_updated_at'
      AND NOT tgisinternal;

    IF existing_trigger_oid IS NOT NULL AND NOT EXISTS (
        SELECT 1
        FROM pg_trigger
        WHERE oid = existing_trigger_oid
          AND tgfoid = expected_trigger_function
          AND tgtype = 19 -- Row-level BEFORE UPDATE only.
          AND tgenabled = 'O'
          AND tgqual IS NULL
          AND tgconstraint = 0::OID
          AND tgconstrrelid = 0::OID
          AND tgconstrindid = 0::OID
          AND NOT tgdeferrable
          AND NOT tginitdeferred
          AND tgnargs = 0
          AND tgoldtable IS NULL
          AND tgnewtable IS NULL
          AND pg_get_triggerdef(oid) NOT ILIKE '%UPDATE OF %'
    ) THEN
        RAISE EXCEPTION
            'Existing mock_qa_entries_set_updated_at trigger differs from the expected definition or properties';
    END IF;

    IF existing_trigger_oid IS NOT NULL THEN
        EXECUTE
            'DROP TRIGGER mock_qa_entries_set_updated_at ON '
            || 'public.mock_qa_entries';
    END IF;
END;
$$;

CREATE TRIGGER mock_qa_entries_set_updated_at
    BEFORE UPDATE ON public.mock_qa_entries
    FOR EACH ROW
    EXECUTE FUNCTION public.mock_qa_entries_set_updated_at_v1();

INSERT INTO public.mock_qa_entries
    (id, question, answer, keywords, topics, is_active)
VALUES
    (
        'b2c7d001-0b8d-4c41-9e84-000000000001',
        'What is Customer Acquisition Cost (CAC)?',
        'Customer Acquisition Cost (CAC) is the average amount a business spends to gain one new customer. Calculate it by dividing sales and marketing costs for a period by the number of new customers acquired in that period. Comparing CAC with customer lifetime value helps a business assess whether its growth is financially sustainable.',
        '["CAC", "customer acquisition cost", "acquisition", "customer", "marketing spend"]'::jsonb,
        '["startup finance", "marketing", "business metrics"]'::jsonb,
        TRUE
    ),
    (
        'b2c7d001-0b8d-4c41-9e84-000000000002',
        'What is a Proof of Concept (PoC)?',
        'A Proof of Concept (PoC) is a small, early experiment used to check whether an idea, product feature, or technology is feasible. A PoC focuses on answering a specific risk or technical question; it is not usually a complete, polished product. Teams use the results to decide whether further investment is worthwhile.',
        '["PoC", "proof of concept", "feasibility", "prototype", "experiment"]'::jsonb,
        '["product development", "startups", "experimentation"]'::jsonb,
        TRUE
    ),
    (
        'b2c7d001-0b8d-4c41-9e84-000000000003',
        'What is Python?',
        'Python is a high-level, general-purpose programming language known for readable syntax and a large ecosystem of libraries. It is commonly used for scripting, web services, automation, data analysis, and machine learning. Beginners can use it to learn programming concepts without needing much boilerplate.',
        '["Python", "programming language", "coding", "automation", "data analysis"]'::jsonb,
        '["programming", "technology", "data"]'::jsonb,
        TRUE
    ),
    (
        'b2c7d001-0b8d-4c41-9e84-000000000004',
        'What is SQL and what is it used for?',
        'SQL (Structured Query Language) is used to work with data in relational databases. A SELECT statement reads data, while INSERT, UPDATE, and DELETE change records. SQL also supports filtering, grouping, joins, and constraints, which help applications retrieve and maintain structured data.',
        '["SQL", "structured query language", "database", "query", "relational data"]'::jsonb,
        '["databases", "programming", "data"]'::jsonb,
        TRUE
    ),
    (
        'b2c7d001-0b8d-4c41-9e84-000000000005',
        'What is a product roadmap?',
        'A product roadmap is a strategic communication tool that describes a product''s direction and the outcomes a team intends to pursue over time. It connects customer needs and business goals to priorities, while leaving room to adapt as evidence changes. A roadmap is not necessarily a fixed list of delivery dates.',
        '["product roadmap", "roadmap", "product strategy", "priorities", "product planning"]'::jsonb,
        '["product management", "strategy", "planning"]'::jsonb,
        TRUE
    ),
    (
        'b2c7d001-0b8d-4c41-9e84-000000000006',
        'What is a freemium business model?',
        'A freemium model provides a useful basic version of a product at no cost and charges for additional features, capacity, or support. The free offering helps people try the product, while paid plans can fund ongoing development. Teams should monitor activation, conversion, retention, and service costs to determine whether the model is sustainable.',
        '["freemium", "free tier", "premium", "subscription", "conversion"]'::jsonb,
        '["business models", "pricing", "startups"]'::jsonb,
        TRUE
    ),
    (
        'b2c7d001-0b8d-4c41-9e84-000000000007',
        'How can I validate a business idea?',
        'Validate a business idea by testing its riskiest assumptions with potential customers before investing heavily in development. Interview people in the target audience, observe how they currently solve the problem, and run a small experiment such as a landing page or manual pilot. Look for evidence of real engagement and willingness to pay, then use what you learn to refine or reconsider the idea.',
        '["business idea validation", "validate an idea", "customer interviews", "demand", "willingness to pay"]'::jsonb,
        '["entrepreneurship", "customer discovery", "experimentation"]'::jsonb,
        TRUE
    ),
    (
        'b2c7d001-0b8d-4c41-9e84-000000000008',
        'What is market research?',
        'Market research is the process of gathering and interpreting information about customers, competitors, and the market. It can help a team estimate demand, understand customer needs, compare alternatives, and make better product or pricing decisions. Useful methods include customer interviews, surveys, competitor analysis, and reviewing reliable industry data.',
        '["market research", "customer research", "competitors", "market size", "customer needs"]'::jsonb,
        '["marketing", "entrepreneurship", "business strategy"]'::jsonb,
        TRUE
    )
ON CONFLICT (id) DO NOTHING;

COMMIT;
