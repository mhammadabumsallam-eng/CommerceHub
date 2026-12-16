BEGIN;

CREATE TABLE IF NOT EXISTS bronze.customers (
    customer_id BIGINT NOT NULL,
    full_name TEXT,
    email TEXT,
    country TEXT,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,

    _run_id TEXT NOT NULL,
    _source_file TEXT NOT NULL,
    _row_number BIGINT NOT NULL,
    _extracted_at TIMESTAMPTZ NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (_source_file, _row_number)
);

CREATE TABLE IF NOT EXISTS bronze.categories (
    category_id BIGINT NOT NULL,
    category_name TEXT,

    _run_id TEXT NOT NULL,
    _source_file TEXT NOT NULL,
    _row_number BIGINT NOT NULL,
    _extracted_at TIMESTAMPTZ NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (_source_file, _row_number)
);

CREATE TABLE IF NOT EXISTS bronze.products (
    product_id BIGINT NOT NULL,
    category_id BIGINT,
    sku TEXT,
    product_name TEXT,
    price NUMERIC(12,2),
    currency CHAR(3),
    is_active BOOLEAN,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,

    _run_id TEXT NOT NULL,
    _source_file TEXT NOT NULL,
    _row_number BIGINT NOT NULL,
    _extracted_at TIMESTAMPTZ NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (_source_file, _row_number)
);

CREATE TABLE IF NOT EXISTS bronze.orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT,
    status TEXT,
    currency CHAR(3),
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,

    _run_id TEXT NOT NULL,
    _source_file TEXT NOT NULL,
    _row_number BIGINT NOT NULL,
    _extracted_at TIMESTAMPTZ NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (_source_file, _row_number)
);

CREATE TABLE IF NOT EXISTS bronze.order_items (
    order_item_id BIGINT NOT NULL,
    order_id BIGINT,
    product_id BIGINT,
    quantity INTEGER,
    unit_price NUMERIC(12,2),
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,

    _run_id TEXT NOT NULL,
    _source_file TEXT NOT NULL,
    _row_number BIGINT NOT NULL,
    _extracted_at TIMESTAMPTZ NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (_source_file, _row_number)
);

CREATE TABLE IF NOT EXISTS bronze.order_status_history (
    event_id BIGINT NOT NULL,
    order_id BIGINT,
    previous_status TEXT,
    new_status TEXT,
    event_at TIMESTAMPTZ,

    _run_id TEXT NOT NULL,
    _source_file TEXT NOT NULL,
    _row_number BIGINT NOT NULL,
    _extracted_at TIMESTAMPTZ NOT NULL,
    _loaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (_source_file, _row_number)
);

COMMIT;