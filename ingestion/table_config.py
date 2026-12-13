
import pyarrow as pa


TIMESTAMP = pa.timestamp("us", tz="UTC")
PRICE = pa.decimal128(12, 2)


TABLE_CONFIG = {

    "orders": {
        "strategy": "incremental",
        "primary_key": "order_id",
        "watermark_column": "updated_at",
        "schema": pa.schema([
            ("order_id", pa.int64()),
            ("customer_id", pa.int64()),
            ("status", pa.string()),
            ("currency", pa.string()),
            ("created_at", TIMESTAMP),
            ("updated_at", TIMESTAMP)
        ])
    },

    "order_items": {
        "strategy": "incremental",
        "primary_key": "order_item_id",
        "watermark_column": "updated_at",
        "schema": pa.schema([
            ("order_item_id", pa.int64()),
            ("order_id", pa.int64()),
            ("product_id", pa.int64()),
            ("quantity", pa.int32()),
            ("unit_price", PRICE),
            ("created_at", TIMESTAMP),
            ("updated_at", TIMESTAMP)
        ])
    },

    "customers": {
        "strategy": "incremental",
        "primary_key": "customer_id",
        "watermark_column": "updated_at",
        "schema": pa.schema([
            ("customer_id", pa.int64()),
            ("full_name", pa.string()),
            ("email", pa.string()),
            ("country", pa.string()),
            ("created_at", TIMESTAMP),
            ("updated_at", TIMESTAMP)
        ])
    },

    "products": {
        "strategy": "incremental",
        "primary_key": "product_id",
        "watermark_column": "updated_at",
        "schema": pa.schema([
            ("product_id", pa.int64()),
            ("category_id", pa.int64()),
            ("sku", pa.string()),
            ("product_name", pa.string()),
            ("price", PRICE),
            ("currency", pa.string()),
            ("is_active", pa.bool_()),
            ("created_at", TIMESTAMP),
            ("updated_at", TIMESTAMP)
        ])
    },

    "categories": {
        "strategy": "full",
        "primary_key": "category_id",
        "watermark_column": None,
        "schema": pa.schema([
            ("category_id", pa.int64()),
            ("category_name", pa.string())
        ])
    },

    "order_status_history": {
        "strategy": "incremental",
        "primary_key": "event_id",
        "watermark_column": "event_at",
        "schema": pa.schema([
            ("event_id", pa.int64()),
            ("order_id", pa.int64()),
            ("previous_status", pa.string()),
            ("new_status", pa.string()),
            ("event_at", TIMESTAMP)
        ])
    }

}
