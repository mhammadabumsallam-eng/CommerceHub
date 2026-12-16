TABLE_CONFIG = {
    "ecommerce.customers": {
        "target_table": "customers",
        "columns": [
            "customer_id",
            "full_name",
            "email",
            "country",
            "created_at",
            "updated_at"
        ]
    },
    "ecommerce.categories": {
        "target_table": "categories",
        "columns": [
            "category_id",
            "category_name"
        ]
    },
    "ecommerce.products": {
        "target_table": "products",
        "columns": [
            "product_id",
            "category_id",
            "sku",
            "product_name",
            "price",
            "currency",
            "is_active",
            "created_at",
            "updated_at"
        ]
    },
    "ecommerce.orders": {
        "target_table": "orders",
        "columns": [
            "order_id",
            "customer_id",
            "status",
            "currency",
            "created_at",
            "updated_at"
        ]
    },
    "ecommerce.order_items": {
        "target_table": "order_items",
        "columns": [
            "order_item_id",
            "order_id",
            "product_id",
            "quantity",
            "unit_price",
            "created_at",
            "updated_at"
        ]
    },
    "ecommerce.order_status_history": {
        "target_table": "order_status_history",
        "columns": [
            "event_id",
            "order_id",
            "previous_status",
            "new_status",
            "event_at"
        ]
    }
}

METADATA_COLUMNS = [
    "_run_id",
    "_source_file",
    "_row_number",
    "_extracted_at"
]