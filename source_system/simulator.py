import os
import random
import logging
import time
import psycopg
import uuid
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


def update_order_status(conn):

    transitions = {
        "pending": "confirmed",
        "confirmed": "processing",
        "processing": "shipped",
        "shipped": "delivered"
    }

    with conn.transaction():
        with conn.cursor() as cur:

            cur.execute("""
                SELECT order_id, status
                FROM ecommerce.orders
                WHERE status IN (
                    'pending', 'confirmed',
                    'processing', 'shipped'
                )
                ORDER BY RANDOM()
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            """)

            order = cur.fetchone()

            if order is None:
                return

            order_id, previous_status = order

            # 5% cancellation probability before shipping
            if previous_status != "shipped" and random.random() < 0.05:
                new_status = "cancelled"
            else:
                new_status = transitions[previous_status]

            cur.execute("""
                UPDATE ecommerce.orders
                SET status = %s,
                    updated_at = NOW()
                WHERE order_id = %s
            """, (new_status, order_id))

            cur.execute("""
                INSERT INTO ecommerce.order_status_history (
                    order_id,
                    previous_status,
                    new_status
                )
                VALUES (%s, %s, %s)
            """, (order_id, previous_status, new_status))

    logging.info(
        "Order %s | Status: %s -> %s",
        order_id,
        previous_status,
        new_status
    )

def generate_customer(conn):
    with conn.transaction():
        with conn.cursor() as cur:

            cur.execute("""
                INSERT INTO ecommerce.customers (
                    full_name,
                    email,
                    country
                )
                VALUES (%s, %s, %s)
                RETURNING customer_id
            """, (
                fake.name(),
                f"{uuid.uuid4().hex}@example.com",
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

            customer_id = cur.fetchone()[0]

    logging.info("New customer registered | ID: %s", customer_id)

def update_product_price(conn):
    with conn.transaction():
        with conn.cursor() as cur:

            cur.execute("""
                SELECT product_id, price
                FROM ecommerce.products
                WHERE is_active = TRUE
                ORDER BY RANDOM()
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            """)

            product = cur.fetchone()

            if product is None:
                return

            product_id, old_price = product

            new_price = max(
                1,
                round(float(old_price) * random.uniform(0.9, 1.1), 2)
            )

            cur.execute("""
                UPDATE ecommerce.products
                SET price = %s,
                    updated_at = NOW()
                WHERE product_id = %s
            """, (new_price, product_id))

    logging.info(
        "Product %s | Price: %.2f -> %.2f SAR",
        product_id,
        old_price,
        new_price
    )



def main():
    logging.info("CommerceHub simulator starting.")

    while True:
        try:
            with get_connection() as conn:
                seed_categories(conn)
                seed_products(conn)
                seed_customers(conn)

                logging.info("Database connected. Simulation running.")

                while True:
                    generate_order(conn)

                    for _ in range(random.randint(1, 5)):
                        update_order_status(conn)

                    if random.random() < 0.20:
                        generate_customer(conn)

                    if random.random() < 0.10:
                        update_product_price(conn)

                    time.sleep(random.randint(5, 15))

        except psycopg.OperationalError as error:
            logging.error("Database connection failure: %s", error)
            logging.info("Retrying in 10 seconds.")
            time.sleep(10)



if __name__ == "__main__":
    main()