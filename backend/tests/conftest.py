"""Pytest fixtures isolating mutable JSON stores and ChromaDB from live workspace data."""

import os
import sys
from pathlib import Path

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import chromadb
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.persona_manager import persona_manager
from app.rag_engine import rag_engine
from app.rate_limiter import rate_limiter
from app.storage import JsonListStore


@pytest.fixture
def isolated_stores(tmp_path, monkeypatch):
    """Redirects telemetry, feedback, and persona stores to temporary files."""
    temp_telemetry = JsonListStore(tmp_path / "telemetry.json", max_items=100)
    temp_feedback = JsonListStore(tmp_path / "feedback.json")

    for module_path in ("app.storage", "app.routers.widget", "app.routers.admin"):
        monkeypatch.setattr(f"{module_path}.telemetry_store", temp_telemetry, raising=False)
        monkeypatch.setattr(f"{module_path}.feedback_store", temp_feedback, raising=False)

    orig_persona_path = persona_manager.config_path
    orig_persona_cfg = dict(persona_manager.config)
    persona_manager.config_path = tmp_path / "persona_config.json"

    # Keep unit tests deterministic regardless of live ALLOWED_WIDGET_ORIGIN in backend/.env
    monkeypatch.setattr(settings, "ALLOWED_WIDGET_ORIGIN", "*")

    # Reset rate limiter buckets per test
    with rate_limiter._lock:
        rate_limiter._ip_records.clear()
        rate_limiter._session_records.clear()
        rate_limiter._global_records.clear()

    try:
        yield {
            "telemetry": temp_telemetry,
            "feedback": temp_feedback,
            "persona": persona_manager,
        }
    finally:
        persona_manager.config_path = orig_persona_path
        persona_manager.config = orig_persona_cfg


@pytest.fixture
def isolated_chroma(tmp_path, monkeypatch):
    """Provides a temporary ChromaDB client/collection for destructive RAG/upload tests."""
    temp_client = chromadb.PersistentClient(
        path=str(tmp_path / "chroma_test"),
        settings=chromadb.config.Settings(anonymized_telemetry=False),
    )
    temp_collection = temp_client.get_or_create_collection(
        name=settings.COLLECTION_NAME,
        embedding_function=rag_engine.embedding_function,
    )
    monkeypatch.setattr(rag_engine, "chroma_client", temp_client)
    monkeypatch.setattr(rag_engine, "collection", temp_collection)
    with rag_engine._count_lock:
        rag_engine._cached_count = None
        rag_engine._cached_docs_list = None
        rag_engine._query_cache.clear()
    with rag_engine._client_lock:
        rag_engine._provider_cooldowns.clear()
    yield rag_engine
    with rag_engine._count_lock:
        rag_engine._cached_count = None
        rag_engine._cached_docs_list = None
        rag_engine._query_cache.clear()
    with rag_engine._client_lock:
        rag_engine._provider_cooldowns.clear()


@pytest.fixture
def client(isolated_stores):
    """Localhost TestClient with isolated JSON stores."""
    return TestClient(app)


@pytest.fixture
def remote_client(isolated_stores):
    """Non-loopback TestClient simulating a remote network peer."""
    return TestClient(app, client=("192.168.1.100", 54321))
