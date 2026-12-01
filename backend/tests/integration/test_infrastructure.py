"""Opt-in PostgreSQL/MinIO integration checks."""

from __future__ import annotations

import hashlib
import os
import uuid

import pytest
from sqlalchemy import text

pytestmark = pytest.mark.integration


def _require_isolated_environment():
    if os.getenv("DIGIFLOW_INTEGRATION") != "1":
        pytest.skip("integration tests are opt-in")
    url = os.getenv("TEST_DATABASE_URL", "")
    bucket = os.getenv("MINIO_TEST_BUCKET", "")
    if "test" not in url.lower() or not bucket.startswith("digiflow-test-"):
        pytest.fail(
            "TEST_DATABASE_URL must target a test database and MINIO_TEST_BUCKET must use digiflow-test- prefix"
        )


def test_postgres_transaction_commit_and_rollback():
    _require_isolated_environment()
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
    from app.core.database import reset_database_cache
    from config import reset_settings

    reset_settings()
    reset_database_cache()
    from app.core.database import get_engine

    engine = get_engine()
    table = f"digiflow_it_{uuid.uuid4().hex[:12]}"
    with engine.begin() as connection:
        connection.execute(text(f'CREATE TABLE "{table}" (id integer primary key, value text)'))
        connection.execute(text(f"INSERT INTO \"{table}\" VALUES (1, 'committed')"))
    try:
        with engine.connect() as connection:
            assert connection.execute(text(f'SELECT value FROM "{table}" WHERE id=1')).scalar() == "committed"
        try:
            with engine.begin() as connection:
                connection.execute(text(f"INSERT INTO \"{table}\" VALUES (2, 'rolled_back')"))
                raise RuntimeError("rollback probe")
        except RuntimeError:
            pass
        with engine.connect() as connection:
            assert connection.execute(text(f'SELECT count(*) FROM "{table}" WHERE id=2')).scalar() == 0
    finally:
        with engine.begin() as connection:
            connection.execute(text(f'DROP TABLE "{table}"'))


def test_minio_upload_download_checksum_delete():
    _require_isolated_environment()
    os.environ["MINIO_BUCKET"] = os.environ["MINIO_TEST_BUCKET"]
    from app.infrastructure.storage.minio_adapter import MinioStorage

    storage = MinioStorage()
    storage.ensure_bucket()
    key = f"integration-tests/{uuid.uuid4().hex}.bin"
    payload = b"digiflow-minio-integration"
    try:
        stored = storage.upload_bytes(payload, key, "application/octet-stream")
        assert stored.sha256 == hashlib.sha256(payload).hexdigest()
        assert storage.download_bytes(key) == payload
        assert storage.stat(key).size == len(payload)
    finally:
        storage.delete(key)
