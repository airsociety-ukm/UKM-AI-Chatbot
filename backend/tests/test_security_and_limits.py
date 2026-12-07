"""Unit tests for input sanitization, origin verification, Pydantic models, and rate limiting."""

from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from app.config import settings
from app.models import ChatRequest, DirectoryTestRequest, FeedbackRequest, PersonaConfigRequest
from app.rate_limiter import SlidingWindowRateLimiter
from app.sanitizer import sanitize_text, validate_prompt_length
from app.security import is_origin_allowed


def test_sanitizer_strips_xss_and_controls():
    dirty = "Hello <script>alert(1)</script><img src=x onerror=alert(2)>javascript:evil() \x00world"
    cleaned = sanitize_text(dirty, max_length=1000, strip_all_html=True)
    assert "<script>" not in cleaned
    assert "onerror" not in cleaned
    assert "javascript:" not in cleaned
    assert "\x00" not in cleaned
    assert "Hello" in cleaned and "world" in cleaned


def test_validate_prompt_length_raises_over_limit():
    validate_prompt_length("ok", max_length=10)
    with pytest.raises(ValueError):
        validate_prompt_length("x" * 11, max_length=10)


def test_pydantic_models_validate_and_sanitize():
    req = ChatRequest(query="<b>Fee</b> deadline?", session_id="sess/123!@#", history=[])
    assert req.query == "Fee deadline?"
    assert req.session_id == "sess123"

    with pytest.raises(ValidationError):
        ChatRequest(query="<script>alert(1)</script>")

    fb = FeedbackRequest(rating=4, is_resolved=True, query="<i>test</i>")
    assert fb.query == "test"

    with pytest.raises(ValidationError):
        PersonaConfigRequest(tone="invalid")

    with pytest.raises(ValidationError):
        DirectoryTestRequest(query="<script>x</script>")


def test_origin_wildcard_subdomain_matching():
    assert is_origin_allowed("https://admissions.ukm.edu.pk", ["*.ukm.edu.pk"]) is True
    assert is_origin_allowed("https://evil-ukm.edu.pk", ["*.ukm.edu.pk"]) is False
    assert is_origin_allowed("https://fakeukm.edu.pk", ["*.ukm.edu.pk"]) is False
    assert is_origin_allowed("https://admissions.ukm.edu.pk", ["https://*.ukm.edu.pk"]) is True
    assert is_origin_allowed("http://admissions.ukm.edu.pk", ["https://*.ukm.edu.pk"]) is False
    assert is_origin_allowed("", ["https://ukm.edu.pk"]) is False


def test_rate_limiter_spoofing_and_anonymous_bucket(monkeypatch):
    rl = SlidingWindowRateLimiter(
        max_requests_per_minute=2,
        ip_burst_multiplier=2,
        max_global_requests_per_minute=5,
    )
    monkeypatch.setattr(settings, "TRUST_PROXY_HEADERS", False)

    req = MagicMock()
    req.client = MagicMock(host="203.0.113.10")
    req.headers = {"X-Forwarded-For": "1.2.3.4"}

    assert rl.get_client_ip(req) == "203.0.113.10"
    assert rl.check(req, session_id=None)[0] is True
    assert rl.check(req, session_id=None)[0] is True
    # 3rd anonymous request from same IP blocked by anon:<ip> bucket
    assert rl.check(req, session_id=None)[0] is False

    monkeypatch.setattr(settings, "TRUST_PROXY_HEADERS", True)
    proxy_req = MagicMock()
    proxy_req.client = MagicMock(host="127.0.0.1")
    proxy_req.headers = {"X-Forwarded-For": "9.9.9.9, 198.51.100.7"}
    assert rl.get_client_ip(proxy_req) == "198.51.100.7"


def test_multi_location_users_concurrent_and_independent_limits(client, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from unittest.mock import patch
    from app.models import ChatResponse
    from app.rag_engine import rag_engine

    monkeypatch.setattr(settings, "TRUST_PROXY_HEADERS", True)
    mock_resp = ChatResponse(answer="OK", is_fallback=False, sources=[], model_used="test")

    def send_from_location(idx: int):
        return client.post(
            "/api/widget/chat",
            headers={
                "X-Site-Key": settings.WIDGET_SITE_KEY,
                "CF-Connecting-IP": f"198.51.100.{10 + idx}",
            },
            json={"query": f"Query from location {idx}", "session_id": f"loc-sess-{idx}"},
        )

    with patch.object(rag_engine, "answer_query", return_value=mock_resp):
        with ThreadPoolExecutor(max_workers=12) as pool:
            responses = list(pool.map(send_from_location, range(12)))

    assert all(r.status_code == 200 for r in responses)


def test_health_endpoints_require_site_key(client):
    assert client.get("/api/widget/health").status_code == 403
    assert client.get("/health").status_code == 403

    headers = {"X-Site-Key": settings.WIDGET_SITE_KEY}
    r1 = client.get("/api/widget/health", headers=headers)
    r2 = client.get("/health", headers=headers)
    assert r1.status_code == 200 and r1.json()["status"] == "healthy"
    assert r2.status_code == 200 and r2.json()["status"] == "healthy"

