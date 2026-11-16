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


def presigned_get_url(key):
    """A GET URL good for 5 minutes."""
    return _client.generate_presigned_url("get_object", Params={"Bucket": _bucket, "Key": key}, ExpiresIn=GET_URL_EXPIRES_IN)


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