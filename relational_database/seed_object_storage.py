"""Creates the local S3 bucket and sets its CORS policy (needed for the browser's direct
presigned-URL uploads, e.g. Foto rápida).

LocalStack Community has no persistence across container restarts/recreations -- that needs
LocalStack Pro (PERSISTENCE=1 + an auth token) -- so the bucket and its CORS policy are gone
every time `docker-compose` recreates the s3 service (e.g. after a port or env change in
compose.yaml). Safe to repeat any time that happens; run it the same way as seed_admin.py.
"""
import os

import boto3
from botocore.exceptions import ClientError

client = boto3.client(
    "s3",
    endpoint_url=os.environ["S3_ENDPOINT_URL"],
    aws_access_key_id=os.environ["S3_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["S3_SECRET_ACCESS_KEY"],
    region_name="us-east-1",
)
bucket = os.environ["S3_BUCKET"]

try:
    client.create_bucket(Bucket=bucket)
    print(f"{bucket}: created")
except ClientError as error:
    if error.response["Error"]["Code"] not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
        raise
    print(f"{bucket}: already exists")

client.put_bucket_cors(
    Bucket=bucket,
    CORSConfiguration={
        "CORSRules": [{"AllowedMethods": ["PUT", "GET"], "AllowedOrigins": ["*"], "AllowedHeaders": ["*"]}]
    },
)
print(f"{bucket}: CORS set")