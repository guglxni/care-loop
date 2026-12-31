-- Evidence behind care events and reported doses, planned calls, and the call limit.
-- Adds tables only. No existing table or row changes.

CREATE TABLE IF NOT EXISTS fact_evidence (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  patient_id uuid NOT NULL REFERENCES patients (id),
  care_event_id uuid REFERENCES care_events (id),
  adherence_log_id uuid REFERENCES adherence_logs (id),
  voice_call_id uuid REFERENCES voice_calls (id),
  source_key text NOT NULL,
  group_key text,
  rule_id text,
  team text,
  quote text,
  quote_check text,
  details jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_fact_evidence_source UNIQUE (patient_id, source_key),
  CONSTRAINT ck_fact_evidence_quote_check
    CHECK (quote_check IS NULL OR quote_check IN ('verified', 'not_found', 'no_transcript'))
);

CREATE INDEX IF NOT EXISTS ix_fact_evidence_care_event_id ON fact_evidence (care_event_id);
CREATE INDEX IF NOT EXISTS ix_fact_evidence_adherence_log_id ON fact_evidence (adherence_log_id);
CREATE INDEX IF NOT EXISTS ix_fact_evidence_voice_call_id ON fact_evidence (voice_call_id);

CREATE TABLE IF NOT EXISTS call_plans (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  patient_id uuid NOT NULL REFERENCES patients (id),
  call_type text NOT NULL,
  local_time text NOT NULL,
  weekdays jsonb NOT NULL DEFAULT '[]'::jsonb,
  active boolean NOT NULL DEFAULT true,
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_call_plans_patient_type UNIQUE (patient_id, call_type),
  CONSTRAINT ck_call_plans_call_type
    CHECK (call_type IN ('medication_adherence', 'weekly_checkin'))
);

CREATE TABLE IF NOT EXISTS scheduled_calls (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  patient_id uuid NOT NULL REFERENCES patients (id),
  call_type text NOT NULL,
  slot_key text NOT NULL,
  due_at timestamptz NOT NULL,
  status text NOT NULL DEFAULT 'pending',
  attempts integer NOT NULL DEFAULT 0,
  bolna_call_id text,
  note text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_scheduled_calls_slot UNIQUE (slot_key),
  CONSTRAINT ck_scheduled_calls_status
    CHECK (status IN ('pending', 'dialing', 'placed', 'answered', 'not_reached', 'skipped'))
);

CREATE INDEX IF NOT EXISTS ix_scheduled_calls_patient_id ON scheduled_calls (patient_id);

CREATE TABLE IF NOT EXISTS call_attempts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  phone_e164 text NOT NULL,
  attempted_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_call_attempts_phone_e164 ON call_attempts (phone_e164);
CREATE INDEX IF NOT EXISTS ix_call_attempts_attempted_at ON call_attempts (attempted_at);

DO $$
DECLARE
  table_name text;
  new_tables text[] := ARRAY['fact_evidence', 'call_plans', 'scheduled_calls', 'call_attempts'];
BEGIN
  FOREACH table_name IN ARRAY new_tables
  LOOP
    EXECUTE format(
      'ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',
      table_name
    );
    EXECUTE format('REVOKE ALL ON TABLE public.%I FROM PUBLIC', table_name);

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
      EXECUTE format('REVOKE ALL ON TABLE public.%I FROM anon', table_name);
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
      EXECUTE format(
        'REVOKE ALL ON TABLE public.%I FROM authenticated',
        table_name
      );
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
      EXECUTE format(
        'GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.%I TO service_role',
        table_name
      );
    END IF;
  END LOOP;
END $$;
