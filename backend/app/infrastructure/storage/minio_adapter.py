from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass

from minio import Minio

from config import get_settings

_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,1023}$")


@dataclass(frozen=True)
class StoredObject:
    key: str
    size: int
    sha256: str
    content_type: str | None


class MinioStorage:
    """Adaptateur privé S3; aucune ACL publique n'est configurée."""

    def __init__(self, client: Minio | None = None):
        settings = get_settings()
        access, secret = settings.require_minio_credentials()
        self.bucket = settings.minio_bucket
        self.client = client or Minio(
            settings.minio_endpoint,
            access_key=access,
            secret_key=secret,
            secure=settings.minio_secure,
        )

    def ensure_bucket(self) -> None:
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)

    @staticmethod
    def validate_key(key: str) -> str:
        if not key or key.startswith(("/", "\\")) or ".." in key.split("/") or not _KEY_RE.fullmatch(key):
            raise ValueError("Invalid object key")
        return key

    def upload_bytes(self, data: bytes, key: str, content_type: str | None = None) -> StoredObject:
        key = self.validate_key(key)
        digest = hashlib.sha256(data).hexdigest()
        self.client.put_object(self.bucket, key, io.BytesIO(data), len(data), content_type=content_type)
        return StoredObject(key, len(data), digest, content_type)

    def download_bytes(self, key: str) -> bytes:
        response = self.client.get_object(self.bucket, self.validate_key(key))
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    def stat(self, key: str):
        return self.client.stat_object(self.bucket, self.validate_key(key))

    def delete(self, key: str) -> None:
        self.client.remove_object(self.bucket, self.validate_key(key))

    def ping(self) -> bool:
        self.client.bucket_exists(self.bucket)
        return True
