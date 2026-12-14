-- CallRec - 2-bosqich: jadvallar (hujjat bo'yicha)
CREATE TABLE IF NOT EXISTS operators (
  id            SERIAL PRIMARY KEY,
  full_name     TEXT NOT NULL,
  folder_name   TEXT NOT NULL UNIQUE,
  ext           VARCHAR(20) UNIQUE,      -- ATS dagi ichki raqam
  token_hash    TEXT NOT NULL,
  computer_name TEXT,
  active        BOOLEAN DEFAULT TRUE,
  last_seen     TIMESTAMP,
  created_at    TIMESTAMP DEFAULT now()
);

CREATE TABLE IF NOT EXISTS calls (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  operator_id     INTEGER REFERENCES operators(id),
  customer_number VARCHAR(32) NOT NULL,
  direction       VARCHAR(3)  NOT NULL,   -- in / out
  started_at      TIMESTAMP   NOT NULL,
  ended_at        TIMESTAMP,
  duration_sec    INTEGER,
  file_path       TEXT,
  file_size       BIGINT,
  sha256          VARCHAR(64),
  status          VARCHAR(12) DEFAULT 'recording'  -- recording/uploaded/saved/failed
);
CREATE INDEX IF NOT EXISTS calls_operator_started_idx ON calls (operator_id, started_at);
CREATE INDEX IF NOT EXISTS calls_customer_number_idx ON calls (customer_number);

CREATE TABLE IF NOT EXISTS audit_log (
  id SERIAL PRIMARY KEY, user_name TEXT, action TEXT,
  call_id UUID, at TIMESTAMP DEFAULT now()
);
