import os
import io
import json
import logging
import argparse

from datetime import datetime

import boto3
import psycopg
import pyarrow.parquet as pq

from psycopg import sql
from botocore.config import Config

from table_config import TABLE_CONFIG, METADATA_COLUMNS


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

BUCKET = os.environ["S3_BUCKET"]
TARGET_SCHEMA = "bronze"

LOAD_BATCH_SIZE = int(
    os.environ.get("LOAD_BATCH_SIZE", "10000")
)


def get_connection():
    return psycopg.connect(
        host=os.environ["WAREHOUSE_DB_HOST"],
        port=os.environ["WAREHOUSE_DB_PORT"],
        dbname=os.environ["WAREHOUSE_DB_NAME"],
        user=os.environ["WAREHOUSE_DB_USER"],
        password=os.environ["WAREHOUSE_DB_PASSWORD"],
        connect_timeout=10
    )


def get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=os.environ["S3_ENDPOINT_URL"],
        aws_access_key_id=os.environ["S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ["S3_SECRET_KEY"],
        region_name="us-east-1",
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"}
        )
    )


def discover_manifests(s3):
    paginator = s3.get_paginator("list_objects_v2")

    manifests = set()

    for page in paginator.paginate(
        Bucket=BUCKET,
        Prefix="manifests/"
    ):
        for obj in page.get("Contents", []):
            key = obj["Key"]

            if key.endswith(".json"):
                manifests.add(key)

    return manifests


def get_loaded_manifests(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT manifest_key
            FROM metadata.loaded_manifests
        """)

        return {row[0] for row in cur.fetchall()}


def read_manifest(s3, manifest_key):
    response = s3.get_object(
        Bucket=BUCKET,
        Key=manifest_key
    )

    with response["Body"] as body:
        return json.loads(body.read())

def load_parquet_file(
    conn,
    s3,
    file_key,
    table_config,
    run_id,
    extracted_at
):
    response = s3.get_object(
        Bucket=BUCKET,
        Key=file_key
    )

    with response["Body"] as body:
        buffer = io.BytesIO(body.read())

    parquet_file = pq.ParquetFile(buffer)

    columns = table_config["columns"]
    target_table = table_config["target_table"]

    all_columns = columns + METADATA_COLUMNS

    copy_query = sql.SQL(
        "COPY {}.{} ({}) FROM STDIN"
    ).format(
        sql.Identifier(TARGET_SCHEMA),
        sql.Identifier(target_table),
        sql.SQL(", ").join(
            sql.Identifier(col) for col in all_columns
        )
    )

    row_number = 0

    with conn.cursor() as cur:
        with cur.copy(copy_query) as copy:

            for batch in parquet_file.iter_batches(
                batch_size=LOAD_BATCH_SIZE,
                columns=columns
            ):
                for row in batch.to_pylist():

                    row_number += 1

                    values = [
                        row[col] for col in columns
                    ]

                    values.extend([
                        run_id,
                        file_key,
                        row_number,
                        extracted_at
                    ])

                    copy.write_row(values)

    logging.info(
        "Loaded file %s | Rows: %s",
        file_key,
        row_number
    )

    return row_number



def load_manifest(conn, s3, manifest_key):

    manifest = read_manifest(s3, manifest_key)

    if manifest["status"] != "completed":
        raise ValueError(
            f"Incomplete manifest: {manifest_key}"
        )

    source_table = manifest["source_table"]
    run_id = manifest["run_id"]

    if source_table not in TABLE_CONFIG:
        raise ValueError(
            f"Unsupported source table: {source_table}"
        )

    table_config = TABLE_CONFIG[source_table]

    extracted_at = datetime.fromisoformat(
        manifest["completed_at"]
    )

    expected_rows = manifest["total_rows"]
    expected_files = manifest["total_files"]
    files = manifest["files"]

    if len(files) != expected_files:
        raise ValueError(
            f"Manifest file count mismatch: {manifest_key}"
        )

    loaded_rows = 0

    with conn.transaction():

        for file in files:

            file_rows = load_parquet_file(
                conn=conn,
                s3=s3,
                file_key=file["key"],
                table_config=table_config,
                run_id=run_id,
                extracted_at=extracted_at
            )

            if file_rows != file["rows"]:
                raise ValueError(
                    f"Row count mismatch: {file['key']}"
                )

            loaded_rows += file_rows

        if loaded_rows != expected_rows:
            raise ValueError(
                f"Manifest row count mismatch: {manifest_key}"
            )

        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO metadata.loaded_manifests (
                    manifest_key,
                    run_id,
                    source_table,
                    total_files,
                    total_rows,
                    loaded_rows,
                    extracted_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                manifest_key,
                run_id,
                source_table,
                expected_files,
                expected_rows,
                loaded_rows,
                extracted_at
            ))

    logging.info(
        "Manifest committed: %s | Files: %s | Rows: %s",
        manifest_key,
        expected_files,
        loaded_rows
    )

    return loaded_rows

def parse_arguments():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--table",
        choices=[
            "all",
            *[
                config["target_table"]
                for config in TABLE_CONFIG.values()
            ]
        ],
        default="all"
    )

    return parser.parse_args()


def main():

    args = parse_arguments()

    if LOAD_BATCH_SIZE <= 0:
        raise ValueError("LOAD_BATCH_SIZE must be positive")

    s3 = get_s3_client()

    failed_manifests = []
    successful_manifests = 0
    total_loaded_rows = 0

    with get_connection() as conn:

        conn.autocommit = True

        available_manifests = discover_manifests(s3)
        loaded_manifests = get_loaded_manifests(conn)

        pending_manifests = sorted(
            available_manifests - loaded_manifests
        )

        if args.table != "all":
            pending_manifests = [
                key for key in pending_manifests
                if key.startswith(
                    f"manifests/{args.table}/"
                )
            ]

        logging.info(
            "Available: %s | Already loaded: %s | Pending: %s",
            len(available_manifests),
            len(available_manifests & loaded_manifests),
            len(pending_manifests)
        )

        for manifest_key in pending_manifests:

            try:
                rows = load_manifest(
                    conn,
                    s3,
                    manifest_key
                )

                total_loaded_rows += rows
                successful_manifests += 1

            except Exception:

                logging.exception(
                    "Failed to load manifest: %s",
                    manifest_key
                )

                failed_manifests.append(manifest_key)

    logging.info(
        "Loading finished | Successful: %s | Failed: %s | Rows: %s",
        successful_manifests,
        len(failed_manifests),
        total_loaded_rows
    )

    if failed_manifests:
        raise RuntimeError(
            f"{len(failed_manifests)} manifest(s) failed"
        )


if __name__ == "__main__":
    main()