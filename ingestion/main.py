
import os
import io
import json
import uuid
import logging
import argparse

from datetime import datetime, timezone, timedelta

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

import pyarrow as pa
import pyarrow.parquet as pq

from table_config import TABLE_CONFIG


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

BUCKET = os.environ["S3_BUCKET"]
BATCH_SIZE = int(os.environ["INGESTION_BATCH_SIZE"])
LOOKBACK_SECONDS = int(os.environ["INGESTION_LOOKBACK_SECONDS"])

SOURCE_SCHEMA = "ecommerce"


# PostgreSQL connection
def get_connection():
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=os.environ["DB_PORT"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        connect_timeout=10,
        row_factory=dict_row
    )


# Object storage connection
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


# Read persistent table watermark
def read_watermark(s3, table_name):

    key = f"metadata/{table_name}.json"

    try:
        response = s3.get_object(
            Bucket=BUCKET,
            Key=key
        )

        with response["Body"] as body:
            metadata = json.loads(body.read())

        return datetime.fromisoformat(
            metadata["last_watermark"]
        )

    except ClientError as error:

        if error.response["Error"]["Code"] == "NoSuchKey":
            logging.info(
                "%s | No watermark found. Initial extraction.",
                table_name
            )
            return None

        raise


# Generic JSON uploader
def upload_json(s3, key, data):

    s3.put_object(
        Bucket=BUCKET,
        Key=key,
        Body=json.dumps(data, indent=4).encode("utf-8"),
        ContentType="application/json"
    )


# Persist successful extraction metadata
def write_watermark(
    s3,
    table_name,
    table_config,
    upper_boundary,
    run_id,
    total_rows
):

    metadata = {
        "source_table": f"{SOURCE_SCHEMA}.{table_name}",
        "strategy": table_config["strategy"],
        "last_watermark": upper_boundary.isoformat(),
        "last_success_at": datetime.now(timezone.utc).isoformat(),
        "last_run_id": run_id,
        "rows_extracted": total_rows
    }

    key = f"metadata/{table_name}.json"

    upload_json(s3, key, metadata)

    logging.info(
        "%s | Successful checkpoint: %s",
        table_name,
        upper_boundary
    )


# Retrieve source database timestamp
def get_upper_boundary(conn):

    with conn.cursor() as cur:

        cur.execute("""
            SELECT statement_timestamp() AS upper_boundary
        """)

        return cur.fetchone()["upper_boundary"]


# Generate extraction SQL dynamically
def build_extraction_query(
    table_name,
    table_config,
    lower_boundary,
    upper_boundary
):

    columns = sql.SQL(", ").join(
        sql.Identifier(column)
        for column in table_config["schema"].names
    )

    source_table = sql.Identifier(
        SOURCE_SCHEMA,
        table_name
    )

    primary_key = sql.Identifier(
        table_config["primary_key"]
    )

    query = sql.SQL(
        "SELECT {} FROM {}"
    ).format(columns, source_table)

    params = []

    if table_config["strategy"] == "incremental":

        watermark_column = sql.Identifier(
            table_config["watermark_column"]
        )

        if lower_boundary is None:

            query += sql.SQL(
                " WHERE {} <= %s"
            ).format(watermark_column)

            params.append(upper_boundary)

        else:

            query += sql.SQL(
                " WHERE {} >= %s AND {} <= %s"
            ).format(
                watermark_column,
                watermark_column
            )

            params.extend([
                lower_boundary,
                upper_boundary
            ])

        query += sql.SQL(
            " ORDER BY {}, {}"
        ).format(
            watermark_column,
            primary_key
        )

    elif table_config["strategy"] == "full":

        query += sql.SQL(
            " ORDER BY {}"
        ).format(primary_key)

    else:
        raise ValueError("Unsupported extraction strategy.")

    return query, params


# Extract records using a server-side cursor
def extract_batches(
    conn,
    table_name,
    table_config,
    lower_boundary,
    upper_boundary
):

    query, params = build_extraction_query(
        table_name,
        table_config,
        lower_boundary,
        upper_boundary
    )

    with conn.cursor(
        name=f"{table_name}_extraction"
    ) as cur:

        cur.execute(query, params)

        while True:

            rows = cur.fetchmany(BATCH_SIZE)

            if not rows:
                break

            yield rows


# Convert records into Parquet
def convert_to_parquet(rows, schema):

    table = pa.Table.from_pylist(
        rows,
        schema=schema
    )

    buffer = io.BytesIO()

    pq.write_table(
        table,
        buffer,
        compression="snappy"
    )

    buffer.seek(0)

    return buffer


# Upload a single Parquet batch
def upload_batch(
    s3,
    table_name,
    table_config,
    run_id,
    batch_number,
    rows
):

    key = (
        f"raw/{table_name}/{run_id}/"
        f"part_{batch_number:06d}.parquet"
    )

    with convert_to_parquet(
        rows,
        table_config["schema"]
    ) as buffer:

        file_size = buffer.getbuffer().nbytes

        s3.put_object(
            Bucket=BUCKET,
            Key=key,
            Body=buffer,
            ContentLength=file_size,
            ContentType="application/octet-stream"
        )

    logging.info(
        "%s | Batch %s | Rows: %s | Bytes: %s",
        table_name,
        batch_number,
        len(rows),
        file_size
    )

    return {
        "key": key,
        "rows": len(rows),
        "size_bytes": file_size
    }


# Publish completed extraction manifest
def write_manifest(
    s3,
    table_name,
    table_config,
    run_id,
    previous_watermark,
    lower_boundary,
    upper_boundary,
    files,
    total_rows
):

    manifest = {
        "run_id": run_id,
        "source_table": f"{SOURCE_SCHEMA}.{table_name}",
        "strategy": table_config["strategy"],
        "status": "completed",
        "previous_watermark": (
            previous_watermark.isoformat()
            if previous_watermark is not None else None
        ),
        "lower_boundary": (
            lower_boundary.isoformat()
            if lower_boundary is not None else None
        ),
        "upper_boundary": upper_boundary.isoformat(),
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "total_rows": total_rows,
        "total_files": len(files),
        "files": files
    }

    key = f"raw/{table_name}/{run_id}/manifest.json"

    upload_json(s3, key, manifest)

    logging.info(
        "%s | Manifest published: %s",
        table_name,
        key
    )


# Execute ingestion for one table
def ingest_table(s3, table_name, table_config):

    run_id = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "_"
        + uuid.uuid4().hex
    )

    logging.info(
        "%s | Extraction started | Strategy: %s",
        table_name,
        table_config["strategy"]
    )

    previous_watermark = None
    lower_boundary = None

    if table_config["strategy"] == "incremental":

        previous_watermark = read_watermark(
            s3,
            table_name
        )

        if previous_watermark is not None:

            lower_boundary = (
                previous_watermark
                - timedelta(seconds=LOOKBACK_SECONDS)
            )

    files = []
    total_rows = 0

    with get_connection() as conn:

        conn.execute("""
            SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,
            READ ONLY
        """)

        upper_boundary = get_upper_boundary(conn)

        if (
            previous_watermark is not None
            and upper_boundary < previous_watermark
        ):
            raise RuntimeError("Source clock moved backwards.")

        logging.info(
            "%s | Extraction window: %s --> %s",
            table_name,
            lower_boundary,
            upper_boundary
        )

        for batch_number, rows in enumerate(
            extract_batches(
                conn,
                table_name,
                table_config,
                lower_boundary,
                upper_boundary
            ),
            start=1
        ):

            file_metadata = upload_batch(
                s3,
                table_name,
                table_config,
                run_id,
                batch_number,
                rows
            )

            files.append(file_metadata)
            total_rows += len(rows)

    write_manifest(
        s3,
        table_name,
        table_config,
        run_id,
        previous_watermark,
        lower_boundary,
        upper_boundary,
        files,
        total_rows
    )

    write_watermark(
        s3,
        table_name,
        table_config,
        upper_boundary,
        run_id,
        total_rows
    )

    logging.info(
        "%s | Completed | Rows: %s | Files: %s",
        table_name,
        total_rows,
        len(files)
    )


# Command-line arguments
def parse_arguments():

    parser = argparse.ArgumentParser(
        description="CommerceHub ingestion engine"
    )

    parser.add_argument(
        "--table",
        choices=["all", *TABLE_CONFIG.keys()],
        default="all"
    )

    return parser.parse_args()


# Coordinate table-level execution
def main():

    if BATCH_SIZE <= 0 or LOOKBACK_SECONDS < 0:
        raise ValueError("Invalid ingestion configuration.")

    args = parse_arguments()

    if args.table == "all":
        selected_tables = list(TABLE_CONFIG.keys())
    else:
        selected_tables = [args.table]

    s3 = get_s3_client()

    successful_tables = []
    failed_tables = []

    for table_name in selected_tables:

        try:

            ingest_table(
                s3,
                table_name,
                TABLE_CONFIG[table_name]
            )

            successful_tables.append(table_name)

        except Exception:

            logging.exception(
                "%s | Extraction failed.",
                table_name
            )

            failed_tables.append(table_name)

    logging.info(
        "Successful tables: %s",
        successful_tables
    )

    logging.info(
        "Failed tables: %s",
        failed_tables
    )

    if failed_tables:
        raise RuntimeError(
            f"Ingestion failed for: {', '.join(failed_tables)}"
        )

    logging.info("CommerceHub ingestion completed successfully.")


if __name__ == "__main__":
    main()
