"""S3-compatible object storage (Step 4).

Screenshots and replay videos live in object storage, never in Postgres;
DB rows only store the returned URLs (`persona_results.video_url` and
`steps[].screenshot_url`).

Env configuration:
  S3_ENDPOINT_URL   internal endpoint containers use (compose: http://minio:9000;
                    in production: the Infriqa S3-compatible endpoint)
  S3_REGION, S3_BUCKET, S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY
  S3_PUBLIC_BASE_URL  browser-facing base (compose: http://localhost:9000/<bucket>);
                    when unset, URLs are presigned instead.

Object key conventions:
  audits/{audit_id}/{persona}/steps/step-{n}.png
  audits/{audit_id}/{persona}/video.webm
"""

import logging
import os

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger(__name__)

BUCKET = os.environ.get("S3_BUCKET", "perspecta-artifacts")


def _client():
    return boto3.client(
        "s3",
        endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None,
        region_name=os.environ.get("S3_REGION", "us-east-1"),
        aws_access_key_id=os.environ.get("S3_ACCESS_KEY_ID") or None,
        aws_secret_access_key=os.environ.get("S3_SECRET_ACCESS_KEY") or None,
        config=BotoConfig(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def _apply_public_read_policy(client) -> None:
    """Allow anonymous GetObject (local dev/demo only, gated by S3_PUBLIC_READ).

    The dashboard renders <img>/<video> straight from S3_PUBLIC_BASE_URL, so
    local MinIO objects must be publicly readable. Production can set
    S3_PUBLIC_READ=false, skip this, and use presigned URLs instead.
    """
    import json

    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": "*",
                "Action": ["s3:GetObject"],
                "Resource": [f"arn:aws:s3:::{BUCKET}/*"],
            }
        ],
    }
    try:
        client.put_bucket_policy(Bucket=BUCKET, Policy=json.dumps(policy))
    except (ClientError, BotoCoreError):
        logger.warning("could not set public-read bucket policy", exc_info=True)


def ensure_bucket() -> None:
    """Create the bucket if missing (local MinIO dev; no-op when it exists)."""
    client = _client()
    try:
        client.head_bucket(Bucket=BUCKET)
    except ClientError as exc:
        if exc.response["Error"]["Code"] not in ("404", "NoSuchBucket"):
            raise
        client.create_bucket(Bucket=BUCKET)
        logger.info("created object storage bucket %s", BUCKET)
    if os.environ.get("S3_PUBLIC_READ", "").lower() in ("1", "true", "yes"):
        _apply_public_read_policy(client)


def object_url(key: str, expires_in: int = 3600) -> str:
    """Browser-usable URL: public base when configured, else a presigned GET URL."""
    public_base = os.environ.get("S3_PUBLIC_BASE_URL", "").rstrip("/")
    if public_base:
        return f"{public_base}/{key}"
    return _client().generate_presigned_url(
        "get_object", Params={"Bucket": BUCKET, "Key": key}, ExpiresIn=expires_in
    )


def upload_bytes(key: str, data: bytes, content_type: str) -> str:
    """Upload bytes under `key` (bucket auto-created) and return its URL."""
    ensure_bucket()
    _client().put_object(Bucket=BUCKET, Key=key, Body=data, ContentType=content_type)
    url = object_url(key)
    logger.info("uploaded s3://%s/%s", BUCKET, key)
    return url


def step_screenshot_key(audit_id: str, persona: str, step_n: int) -> str:
    return f"audits/{audit_id}/{persona}/steps/step-{step_n}.png"


def video_key(audit_id: str, persona: str) -> str:
    return f"audits/{audit_id}/{persona}/video.webm"
