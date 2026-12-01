from __future__ import annotations

import pytest


class _Response:
    def __init__(self, data):
        self._data = data

    def read(self):
        return self._data

    def close(self):
        pass

    def release_conn(self):
        pass


class _Client:
    def __init__(self):
        self.objects = {}

    def bucket_exists(self, bucket):
        return True

    def put_object(self, bucket, key, stream, length, content_type=None):
        self.objects[key] = stream.read()

    def get_object(self, bucket, key):
        return _Response(self.objects[key])

    def stat_object(self, bucket, key):
        return type("Stat", (), {"size": len(self.objects[key])})()

    def remove_object(self, bucket, key):
        del self.objects[key]


def test_key_validation_and_round_trip(monkeypatch):
    from app.infrastructure.storage.minio_adapter import MinioStorage

    monkeypatch.setenv("MINIO_ACCESS_KEY", "unit-access")
    monkeypatch.setenv("MINIO_SECRET_KEY", "unit-secret")
    client = _Client()
    storage = MinioStorage(client=client)
    stored = storage.upload_bytes(b"unit-payload", "unit/test.bin")
    assert storage.download_bytes(stored.key) == b"unit-payload"
    assert storage.stat(stored.key).size == 12
    storage.delete(stored.key)
    with pytest.raises(ValueError):
        storage.validate_key("../escape")
