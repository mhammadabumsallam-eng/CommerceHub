BEGIN;

CREATE INDEX IF NOT EXISTS idx_customers_run_id
ON bronze.customers (_run_id);

CREATE INDEX IF NOT EXISTS idx_categories_run_id
ON bronze.categories (_run_id);

CREATE INDEX IF NOT EXISTS idx_products_run_id
ON bronze.products (_run_id);

CREATE INDEX IF NOT EXISTS idx_orders_run_id
ON bronze.orders (_run_id);

CREATE INDEX IF NOT EXISTS idx_order_items_run_id
ON bronze.order_items (_run_id);

CREATE INDEX IF NOT EXISTS idx_order_status_history_run_id
ON bronze.order_status_history (_run_id);

COMMIT;