BEGIN;

CREATE TABLE IF NOT EXISTS metadata.loaded_manifests (
    manifest_key TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    source_table TEXT NOT NULL,
    total_files INTEGER NOT NULL,
    total_rows BIGINT NOT NULL,
    loaded_rows BIGINT NOT NULL,
    extracted_at TIMESTAMPTZ NOT NULL,
    loaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_loaded_manifests_source
ON metadata.loaded_manifests (source_table);

COMMIT;