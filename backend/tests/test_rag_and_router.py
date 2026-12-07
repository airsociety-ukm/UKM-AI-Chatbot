"""Tests for RAG engine, DirectoryRouter, and PersonaManager using isolated storage."""

from unittest.mock import patch

from app.directory_router import directory_router
from app.persona_manager import PersonaManager


def test_directory_router_matches_departments_and_default():
    text, dept = directory_router.route_query("When do I pay my semester tuition fee challan?")
    assert dept is not None and dept.id == "fees"
    assert "Treasurer" in text

    fb_text, fb_dept = directory_router.route_query("xyzzy unknown unrelated topic")
    assert fb_dept is not None and fb_dept.id == "general_helpdesk"
    assert "Facilitation Desk" in fb_text


def test_persona_manager_normalization_tokens_and_prompts(tmp_path, monkeypatch):
    monkeypatch.setattr("app.persona_manager.PERSONA_FILE", tmp_path / "persona.json")
    pm = PersonaManager()

    pm.save_config(
        {
            "tone": "custom",
            "response_length": "concise",
            "grounding_strictness": "strict",
            "greeting_template": "Welcome!",
            "fallback_template": "Please contact Registrar.",
            "custom_prompt": "Custom voice for {university_name}.",
        }
    )
    assert pm.config["strictness"] == "strict"
    assert pm.config["greeting"] == "Welcome!"
    assert pm.config["fallback_message"] == "Please contact Registrar."
    assert pm.config["custom_system_prompt"] == "Custom voice for {university_name}."
    assert pm.get_max_tokens() == 150

    pm.save_config({"response_length": "balanced"})
    assert pm.get_max_tokens() == 350

    pm.save_config({"response_length": "detailed"})
    assert pm.get_max_tokens() == 700

    prompt = pm.build_system_prompt(has_context=False, query="What is the deadline?")
    assert "Custom voice for University of Kamalia." in prompt
    assert "STRICT FACT MODE" in prompt
    assert "Please contact Registrar." in prompt


def test_rag_chunk_ingest_retrieve_delete_and_fallback(isolated_chroma):
    sample_doc = (
        "# Tuition Policy\n"
        "BS Computer Science tuition fee is PKR 45,000 per semester. "
        "Late fee penalty applies after the due date.\n\n"
        "# Attendance Policy\n"
        "Minimum 80% attendance is mandatory to sit in final examinations."
    ).encode("utf-8")

    chunks_added = isolated_chroma.ingest_document("ukm_policy.txt", sample_doc)
    assert chunks_added >= 2

    stats = isolated_chroma.get_stats()
    assert stats["total_chunks"] == chunks_added
    assert stats["unique_documents"] == 1

    hits = isolated_chroma.retrieve_context("What is the BS Computer Science tuition fee?")
    assert len(hits) >= 1
    assert any("45,000" in h["content"] for h in hits)

    with patch.object(isolated_chroma, "is_api_key_valid", return_value=False):
        resp = isolated_chroma.answer_query("What is the tuition fee for BS Computer Science?")
        assert resp.is_fallback is False
        assert resp.model_used == "ukm-vector-grounding-engine"
        assert "45,000" in resp.answer

        # Exact-match founder easter eggs trigger cleanly without affecting normal queries
        envy_resp = isolated_chroma.answer_query("Envy")
        assert envy_resp.model_used == "protocol-envy-overlord"
        void_resp = isolated_chroma.answer_query("VOID")
        assert void_resp.model_used == "protocol-void-commander"
        normal_void = isolated_chroma.answer_query("void challan")
        assert normal_void.model_used != "protocol-void-commander"

    deleted = isolated_chroma.delete_document("ukm_policy.txt")
    assert deleted == chunks_added
    assert isolated_chroma.get_stats()["total_chunks"] == 0


def test_multi_provider_resolution_and_failover(isolated_chroma, monkeypatch):
    from unittest.mock import MagicMock
    from app.config import settings

    monkeypatch.setattr(settings, "LLM_PROVIDER", "auto")
    monkeypatch.setattr(settings, "LLM_PRIORITY", "groq,gemini,openai,local")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "gsk_valid_test_key_123")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "AIza_valid_test_key_123")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "sk_valid_test_key_123")
    monkeypatch.setattr(settings, "LOCAL_LLM_ENABLED", True)

    providers = isolated_chroma.get_configured_providers()
    assert [p[0] for p in providers] == ["groq", "gemini", "openai", "local"]
    assert isolated_chroma.is_api_key_valid() is True

    # Explicit single provider selection (local works even if LOCAL_LLM_ENABLED=False)
    monkeypatch.setattr(settings, "LOCAL_LLM_ENABLED", False)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "local")
    local_only = isolated_chroma.get_configured_providers()
    assert len(local_only) == 1 and local_only[0][0] == "local"

    # Failover from failing groq client to succeeding gemini client
    monkeypatch.setattr(settings, "LLM_PROVIDER", "auto")
    failing_client = MagicMock()
    failing_client.chat.completions.create.side_effect = RuntimeError("Groq rate limit")

    ok_choice = MagicMock()
    ok_choice.message.content = "Gemini answered cleanly."
    ok_client = MagicMock()
    ok_client.chat.completions.create.return_value = MagicMock(choices=[ok_choice])

    def fake_get_client(provider, _key, _url):
        return failing_client if provider == "groq" else ok_client

    with patch.object(isolated_chroma, "_get_llm_client", side_effect=fake_get_client):
        resp = isolated_chroma.answer_query("Hello!")
        assert resp.answer == "Gemini answered cleanly."
        assert resp.model_used.startswith("gemini:")
        assert resp.is_fallback is False

        # Second user query immediately skips failing groq due to circuit-breaker cooldown
        calls = []

        def tracking_get_client(provider, _key, _url):
            calls.append(provider)
            return ok_client

        with patch.object(isolated_chroma, "_get_llm_client", side_effect=tracking_get_client):
            resp2 = isolated_chroma.answer_query("Second user query")
            assert resp2.answer == "Gemini answered cleanly."
            assert calls == ["gemini"]


def test_query_cache_hit_and_invalidation(isolated_chroma):
    doc = b"# Exam Policy\nFinal exams require 80% minimum attendance."
    isolated_chroma.ingest_document("exam.txt", doc)

    with patch.object(isolated_chroma.collection, "query", wraps=isolated_chroma.collection.query) as spy_query:
        first = isolated_chroma.retrieve_context("minimum attendance for final exams")
        second = isolated_chroma.retrieve_context("minimum attendance for final exams")
        assert len(first) >= 1 and first == second
        assert spy_query.call_count == 1

        # Mutating collection invalidates query cache
        isolated_chroma.delete_document("exam.txt")
        assert isolated_chroma.retrieve_context("minimum attendance for final exams") == []


