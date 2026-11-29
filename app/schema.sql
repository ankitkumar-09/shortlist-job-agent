CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS jobs (
    id text PRIMARY KEY, board text NOT NULL, company text NOT NULL, title text NOT NULL,
    location text NOT NULL, description text NOT NULL, url text NOT NULL,
    source_updated text NOT NULL, fingerprint text NOT NULL, embedding vector(384) NOT NULL,
    location_key text NOT NULL, countries text[] NOT NULL, region text NOT NULL,
    remote boolean NOT NULL, internship boolean NOT NULL,
    active boolean NOT NULL DEFAULT true, first_seen timestamptz NOT NULL DEFAULT now(),
    terms tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('english',title), 'A') ||
        setweight(to_tsvector('english',company), 'B') ||
        setweight(to_tsvector('english',description), 'C')
    ) STORED
);
CREATE INDEX IF NOT EXISTS jobs_terms ON jobs USING gin(terms) WHERE active;
CREATE INDEX IF NOT EXISTS jobs_semantic ON jobs USING hnsw(embedding vector_cosine_ops) WHERE active;
CREATE INDEX IF NOT EXISTS jobs_board ON jobs(board);
CREATE TABLE IF NOT EXISTS boards (
    board text PRIMARY KEY, checked_at timestamptz NOT NULL DEFAULT now(),
    succeeded_at timestamptz, count integer, last_error text
);
CREATE TABLE IF NOT EXISTS sessions (
    id uuid PRIMARY KEY, preferences jsonb NOT NULL DEFAULT '{}',
    turns jsonb NOT NULL DEFAULT '[]', result_ids jsonb NOT NULL DEFAULT '[]',
    updated_at timestamptz NOT NULL DEFAULT now()
);
