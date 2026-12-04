BEGIN;

CREATE TABLE IF NOT EXISTS ecommerce.seed_history (
    seed_name VARCHAR(100) PRIMARY KEY,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMIT;