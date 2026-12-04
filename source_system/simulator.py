import os
import random
import logging
import time
import psycopg
from faker import Faker

fake = Faker()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)


def get_connection():
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=os.environ["DB_PORT"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        connect_timeout=10
    )


def seed_completed(cur, seed_name):
    cur.execute("""
        SELECT EXISTS (
            SELECT 1
            FROM ecommerce.seed_history
            WHERE seed_name = %s
        )
    """, (seed_name,))

    return cur.fetchone()[0]


def mark_seed_completed(cur, seed_name):
    cur.execute("""
        INSERT INTO ecommerce.seed_history (seed_name)
        VALUES (%s)
    """, (seed_name,))


def seed_categories(conn):
    categories = [
        "Electronics",
        "Fashion",
        "Home & Kitchen",
        "Sports",
        "Beauty",
        "Books",
        "Gaming",
        "Office Supplies",
        "Groceries",
        "Accessories"
    ]

    with conn.transaction():
        with conn.cursor() as cur:

            if seed_completed(cur, "initial_categories"):
                logging.info("Categories already seeded. Skipping.")
                return

            cur.executemany("""
                INSERT INTO ecommerce.categories (category_name)
                VALUES (%s)
            """, [(category,) for category in categories])

            mark_seed_completed(cur, "initial_categories")

    logging.info("Seeded %s categories.", len(categories))


def seed_products(conn, count=200):
    with conn.transaction():
        with conn.cursor() as cur:

            if seed_completed(cur, "initial_products"):
                logging.info("Products already seeded. Skipping.")
                return

            cur.execute("""
                SELECT category_id, category_name
                FROM ecommerce.categories
            """)

            categories = cur.fetchall()
            products = []

            for i in range(1, count + 1):
                category_id, category_name = random.choice(categories)

                products.append((
                    category_id,
                    f"SKU-{i:06d}",
                    f"{category_name} Product {i}",
                    round(random.uniform(10, 2500), 2),
                    "SAR"
                ))

            cur.executemany("""
                INSERT INTO ecommerce.products (
                    category_id,
                    sku,
                    product_name,
                    price,
                    currency
                )
                VALUES (%s, %s, %s, %s, %s)
            """, products)

            mark_seed_completed(cur, "initial_products")

    logging.info("Seeded %s products.", count)


def seed_customers(conn, count=1000):
    with conn.transaction():
        with conn.cursor() as cur:

            if seed_completed(cur, "initial_customers"):
                logging.info("Customers already seeded. Skipping.")
                return

            customers = []

            for i in range(1, count + 1):
                customers.append((
                    fake.name(),
                    f"customer{i}@example.com",
                    random.choice([
                        "Saudi Arabia",
                        "United Arab Emirates",
                        "Jordan",
                        "Kuwait",
                        "Qatar",
                        "Bahrain",
                        "Oman"
                    ])
                ))

            cur.executemany("""
                INSERT INTO ecommerce.customers (
                    full_name,
                    email,
                    country
                )
                VALUES (%s, %s, %s)
            """, customers)

            mark_seed_completed(cur, "initial_customers")

    logging.info("Seeded %s customers.", count)


# ORDERS GENERATION #
def generate_order(conn):
    with conn.transaction():
        with conn.cursor() as cur:

            # Select a random customer
            cur.execute("""
                SELECT customer_id
                FROM ecommerce.customers
                ORDER BY RANDOM()
                LIMIT 1
            """)

            customer_id = cur.fetchone()[0]

            # Select random active products
            cur.execute("""
                SELECT product_id, price
                FROM ecommerce.products
                WHERE is_active = TRUE
                AND currency = 'SAR'
                ORDER BY RANDOM()
                LIMIT %s
            """, (random.randint(1, 5),))

            products = cur.fetchall()

            if not products:
                raise RuntimeError("No active products available.")

            # Create the order
            cur.execute("""
                INSERT INTO ecommerce.orders (
                    customer_id,
                    status,
                    currency
                )
                VALUES (%s, 'pending', 'SAR')
                RETURNING order_id
            """, (customer_id,))

            order_id = cur.fetchone()[0]

            # Create order items
            items = [
                (
                    order_id,
                    product_id,
                    random.randint(1, 3),
                    price
                )
                for product_id, price in products
            ]

            cur.executemany("""
                INSERT INTO ecommerce.order_items (
                    order_id,
                    product_id,
                    quantity,
                    unit_price
                )
                VALUES (%s, %s, %s, %s)
            """, items)

            # Record initial order status
            cur.execute("""
                INSERT INTO ecommerce.order_status_history (
                    order_id,
                    previous_status,
                    new_status
                )
                VALUES (%s, NULL, 'pending')
            """, (order_id,))

            total_amount = sum(
                item[2] * item[3] for item in items
            )

    logging.info(
        "Order %s | Customer %s | Products %s | Total %.2f SAR",
        order_id,
        customer_id,
        len(items),
        total_amount
    )

def main():
    logging.info("CommerceHub simulator starting.")

    with get_connection() as conn:
        seed_categories(conn)
        seed_products(conn)
        seed_customers(conn)

        logging.info("Initial seeding completed.")
        logging.info("Starting continuous order generation.")

        while True:
            generate_order(conn)
            time.sleep(random.randint(5, 15))



if __name__ == "__main__":
    main()