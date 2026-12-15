import os

import boto3
from botocore.config import Config 
from botocore.exceptions import ClientError

PUT_URL_EXPIRES_IN = 900 # 15 minutes, per Upload.upload_url
GET_URL_EXPIRES_IN = 300 # 5 minutes, per SignedUrl

_client = boto3.client(
    "s3",
    endpoint_url=os.environ["S3_ENDPOINT_URL"],
    aws_access_key_id=os.environ["S3_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["S3_SECRET_ACCESS_KEY"],
    region_name="us-east-1",
    config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
)
_bucket = os.environ["S3_BUCKET"]

def presigned_put_url(key, content_type):
    """A PUT URL good for 15 minutes; the client must send Content-Type: content_type."""
    url = _client.generate_presigned_url(
        "put_object", Params={"Bucket": _bucket, "Key": key, "ContentType": content_type}, ExpiresIn=PUT_URL_EXPIRES_IN,
    )
    return url, {"Content-Type": content_type}


def presigned_get_url(key, content_type=None, disposition=None):
    """A GET URL good for 5 minutes."""
    params = {"Bucket": _bucket, "Key": key}
    if content_type:
        params["ResponseContentType"] = content_type
    if disposition:
        params["ResponseContentDisposition"] = disposition
    return _client.generate_presigned_url("get_object", Params=params, ExpiresIn=GET_URL_EXPIRES_IN)


def put_object(key, data, content_type):
    """Uploads bytes straight from the server (the worker's PDFs; client uploads use a presigned PUT instead)."""
    _client.put_object(Bucket=_bucket, Key=key, Body=data, ContentType=content_type)


def get_object(key):
    """Downloads an object's bytes straight to the server (the Acta worker embedding attached files)."""
    return _client.get_object(Bucket=_bucket, Key=key)["Body"].read()


def object_exists(key):
    try:
        _client.head_object(Bucket=_bucket, Key=key)
        return True
    except ClientError as error:
        if error.response["Error"]["Code"] in ("404", "NoSuchKey"):
            return False
        raise


def copy_object(source_key, destination_key):
    _client.copy_object(Bucket=_bucket, CopySource={"Bucket": _bucket, "Key": source_key}, Key=destination_key)


def delete_object(key):
    _client.delete_object(Bucket=_bucket, Key=key)


def list_objects(prefix):
    """Every key under prefix, mapped to its real size in bytes -- paginated."""
    sizes = {}
    paginator = _client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=_bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            sizes[obj["Key"]] = obj["Size"]
    return sizes


def bucket_reachable():
    """For the admin dashboard's service-status check -- any failure (network, credentials,
    missing bucket) just means storage reads as down, not a 500."""
    try:
        _client.head_bucket(Bucket=_bucket)
        return True
    except Exception:
        return False