from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import Settings
from app.services.exceptions import NotFoundError


@dataclass(frozen=True)
class StoredObject:
    key: str
    content_type: str
    size_bytes: int


def detect_image_format(data: bytes) -> tuple[str, str]:
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"
    raise ValueError("Unsupported image format. Allowed: JPEG, PNG, WEBP.")


def detect_image_format_from_key(key: str) -> tuple[str, str]:
    lower = key.lower()
    if lower.endswith(".jpg") or lower.endswith(".jpeg"):
        return "jpg", "image/jpeg"
    if lower.endswith(".png"):
        return "png", "image/png"
    if lower.endswith(".webp"):
        return "webp", "image/webp"
    return "bin", "application/octet-stream"


class S3MediaStorage:
    def __init__(self, settings: Settings) -> None:
        self._bucket = settings.s3_bucket
        self._prefix = settings.s3_key_prefix.strip("/")
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            region_name=settings.s3_region,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
            config=Config(
                signature_version="s3v4",
                retries={"max_attempts": 3, "mode": "standard"},
            ),
        )

    def _build_key(self, folder: str, owner_id: int, ext: str) -> str:
        clean_folder = folder.strip("/")
        name = f"{uuid4().hex}.{ext}"
        if self._prefix:
            return f"{self._prefix}/{clean_folder}/{owner_id}/{name}"
        return f"{clean_folder}/{owner_id}/{name}"

    def upload_image(self, *, folder: str, owner_id: int, data: bytes, content_type: str, ext: str) -> StoredObject:
        key = self._build_key(folder=folder, owner_id=owner_id, ext=ext)
        self._client.put_object(
            Bucket=self._bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
        return StoredObject(key=key, content_type=content_type, size_bytes=len(data))

    def delete_object(self, key: str | None) -> None:
        if not key:
            return
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code not in {"NoSuchKey", "404"}:
                raise

    def get_bytes(self, key: str) -> bytes:
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            status_code = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if code in {"NoSuchKey", "404"} or status_code == 404:
                raise NotFoundError("Файл не найден в хранилище") from exc
            raise

        body = response["Body"]
        try:
            return body.read()
        finally:
            body.close()