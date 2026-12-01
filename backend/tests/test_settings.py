"""Offline tests for the centralized settings contract."""

import os
from contextlib import contextmanager


@contextmanager
def environment(**values):
    names = {
        "APP_ENV", "LLM_PROVIDER", "LLM_MODEL", "OPENAI_API_KEY",
        "EMBEDDING_PROVIDER", "EMBEDDING_MODEL", "CHROMA_OPENAI_API_KEY",
        "CORS_ORIGINS", "CHUNK_SIZE", "MINIO_SECRET_KEY",
    }
    previous = {key: os.environ.get(key) for key in names}
    for key in names:
        os.environ.pop(key, None)
    os.environ.update(values)
    try:
        yield
    finally:
        for key in names:
            os.environ.pop(key, None)
        for key, value in previous.items():
            if value is not None:
                os.environ[key] = value


def load_settings(**values):
    import config.settings as settings_module
    settings_module.reset_settings()
    return settings_module.get_settings()


def test_settings_reads_and_parses_environment():
    with environment(
        APP_ENV="test",
        LLM_PROVIDER="ollama",
        LLM_MODEL="qwen-test",
        CORS_ORIGINS="http://localhost:3000, http://localhost:5173",
        CHUNK_SIZE="640",
    ):
        settings = load_settings()
        assert settings.app_env == "test"
        assert settings.llm_provider == "ollama"
        assert settings.llm_model == "qwen-test"
        assert settings.cors_origins == ["http://localhost:3000", "http://localhost:5173"]
        assert settings.chunk_size == 640


def test_ollama_does_not_require_openai_key():
    with environment(LLM_PROVIDER="ollama"):
        load_settings().validate_llm()


def test_openai_requires_key_only_when_llm_is_openai():
    with environment(LLM_PROVIDER="openai"):
        try:
            load_settings().validate_llm()
        except RuntimeError as exc:
            assert "no API key" in str(exc)
        else:
            raise AssertionError("OpenAI validation accepted a missing key")


def test_embedding_provider_has_its_own_requirement():
    with environment(LLM_PROVIDER="ollama", EMBEDDING_PROVIDER="openai"):
        try:
            load_settings().validate_embeddings()
        except RuntimeError as exc:
            assert "no API key" in str(exc)
        else:
            raise AssertionError("Embedding validation accepted a missing key")


def test_secret_is_not_exposed_by_repr():
    with environment(LLM_PROVIDER="ollama", MINIO_SECRET_KEY="test-only-secret"):
        settings = load_settings()
        assert "test-only-secret" not in repr(settings)
        assert "test-only-secret" not in str(settings)
