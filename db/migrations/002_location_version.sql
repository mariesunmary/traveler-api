-- "I в раю муха сяде": optimistic locking для locations (варіант а)
ALTER TABLE locations
    ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0);
