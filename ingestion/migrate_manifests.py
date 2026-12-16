import os
import boto3
from botocore.config import Config

BUCKET = os.environ["S3_BUCKET"]

s3 = boto3.client(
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

paginator = s3.get_paginator("list_objects_v2")

migrated = 0

for page in paginator.paginate(
    Bucket=BUCKET,
    Prefix="raw/"
):
    for obj in page.get("Contents", []):
        old_key = obj["Key"]

        if not old_key.endswith("/manifest.json"):
            continue

        _, table_name, run_id, _ = old_key.split("/")

        new_key = f"manifests/{table_name}/{run_id}.json"

        s3.copy_object(
            Bucket=BUCKET,
            CopySource={
                "Bucket": BUCKET,
                "Key": old_key
            },
            Key=new_key
        )

        migrated += 1

        print(f"Migrated: {old_key} -> {new_key}")

print(f"Total manifests migrated: {migrated}")