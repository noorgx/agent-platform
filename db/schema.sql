-- Agent platform schema. Access rights live in the database (row-level security),
-- so a bug in the agent or a tool server cannot leak a document the user may not read.
CREATE EXTENSION IF NOT EXISTS vector;

DO $$ BEGIN
  CREATE ROLE app_reader LOGIN PASSWORD 'reader-lab-only' NOBYPASSRLS;
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- Groups of the current caller, set per transaction by the tool server from a verified token.
-- Unset means no groups: every policy below then matches nothing (fail closed).
CREATE OR REPLACE FUNCTION current_groups() RETURNS text[]
LANGUAGE sql STABLE AS $$
  SELECT coalesce(string_to_array(nullif(current_setting('app.groups', true), ''), ','), '{}')
$$;

CREATE TABLE IF NOT EXISTS documents (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  slug           text NOT NULL UNIQUE,
  title          text NOT NULL,
  owner          text NOT NULL,
  allowed_groups text[] NOT NULL CHECK (cardinality(allowed_groups) > 0),
  content_hash   text NOT NULL,
  updated_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS documents_groups_idx ON documents USING gin (allowed_groups);

CREATE TABLE IF NOT EXISTS chunks (
  id          bigserial PRIMARY KEY,
  document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  ord         int NOT NULL,
  heading     text NOT NULL,
  content     text NOT NULL,
  embedding   vector(1024) NOT NULL,
  tsv         tsvector GENERATED ALWAYS AS (to_tsvector('english', heading || ' ' || content)) STORED,
  UNIQUE (document_id, ord)
);
CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_tsv_idx ON chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS chunks_document_idx ON chunks (document_id);

ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE chunks ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS documents_by_group ON documents;
CREATE POLICY documents_by_group ON documents FOR SELECT TO app_reader
  USING (allowed_groups && current_groups());
DROP POLICY IF EXISTS chunks_by_group ON chunks;
CREATE POLICY chunks_by_group ON chunks FOR SELECT TO app_reader
  USING (EXISTS (SELECT 1 FROM documents d WHERE d.id = chunks.document_id AND d.allowed_groups && current_groups()));

CREATE TABLE IF NOT EXISTS people (
  id         int PRIMARY KEY,
  name       text NOT NULL,
  email      text NOT NULL UNIQUE,
  department text NOT NULL,
  title      text NOT NULL,
  office     text NOT NULL,
  manager_id int REFERENCES people(id)
);

CREATE TABLE IF NOT EXISTS tickets (
  id              bigserial PRIMARY KEY,
  created_by      text NOT NULL,
  category        text NOT NULL CHECK (category IN ('software', 'hardware', 'access', 'other')),
  title           text NOT NULL CHECK (length(title) BETWEEN 5 AND 120),
  body            text NOT NULL,
  status          text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'closed')),
  idempotency_key text NOT NULL UNIQUE,
  created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS tickets_created_by_idx ON tickets (created_by, created_at DESC);

-- Audit of every answer: who asked, which team paid, scores, cost. Never the answer text for HR/exec data.
CREATE TABLE IF NOT EXISTS answer_audit (
  id            bigserial PRIMARY KEY,
  trace_id      text NOT NULL UNIQUE,
  user_id       text NOT NULL,
  team          text NOT NULL,
  question_hash text NOT NULL,
  outcome       text NOT NULL CHECK (outcome IN ('answered', 'refused', 'blocked', 'over_budget', 'error')),
  groundedness  numeric(4,3),
  citation_ok   boolean,
  relevance     numeric(4,3),
  cost_usd      numeric(12,6) NOT NULL DEFAULT 0,
  latency_ms    int NOT NULL,
  cited_docs    text[] NOT NULL DEFAULT '{}',
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS answer_audit_team_time_idx ON answer_audit (team, created_at DESC);

GRANT SELECT ON documents, chunks, people TO app_reader;
GRANT SELECT, INSERT, UPDATE ON tickets TO app_reader;
ALTER TABLE tickets ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tickets_own ON tickets;
CREATE POLICY tickets_own ON tickets FOR ALL TO app_reader
  USING (created_by = current_setting('app.user', true))
  WITH CHECK (created_by = current_setting('app.user', true));
GRANT USAGE ON SEQUENCE tickets_id_seq TO app_reader;

INSERT INTO people VALUES
 (1, 'Erin de Boer',  'erin@kestrel.example',  'Executive',   'Chief Executive Officer', 'Rotterdam', NULL),
 (2, 'Carol Smit',    'carol@kestrel.example', 'People',      'Head of People',          'Rotterdam', 1),
 (3, 'Bob Meijer',    'bob@kestrel.example',   'Finance',     'Finance Controller',      'Rotterdam', 1),
 (4, 'Alice Bakker',  'alice@kestrel.example', 'Engineering', 'Senior Platform Engineer','Utrecht',   6),
 (5, 'Dan Visser',    'dan@kestrel.example',   'Sales',       'Account Manager',         'Antwerp',   7),
 (6, 'Yusuf Kaya',    'yusuf@kestrel.example', 'Engineering', 'Head of Engineering',     'Utrecht',   1),
 (7, 'Sara Jansen',   'sara@kestrel.example',  'Sales',       'Head of Sales',           'Antwerp',   1),
 (8, 'Tom Peeters',   'tom@kestrel.example',   'IT',          'IT Support Lead',         'Rotterdam', 6)
ON CONFLICT (id) DO NOTHING;
