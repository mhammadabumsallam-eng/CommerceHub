import os
import psycopg


def main():
    with psycopg.connect(
        host=os.environ["DB_HOST"],
        port=os.environ["DB_PORT"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        connect_timeout=10
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM public.persistence_test;")

            for row in cur.fetchall():
                print(row)


if __name__ == "__main__":
    main()