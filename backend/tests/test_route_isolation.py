"""Route isolation, localhost IP filtering, anti-tunnel, and CORS zone tests."""

from pathlib import Path
from unittest.mock import patch

import pytest

from app.admin_security import is_admin_route, is_widget_route
from app.config import settings
from app.models import ChatResponse
from app.rag_engine import rag_engine

MOCK_CHAT_RESPONSE = ChatResponse(
    answer="Strict isolation verified.",
    is_fallback=False,
    sources=[],
    model_used="test-mock-engine",
)


@pytest.mark.parametrize(
    "path",
    [
        "/api/widget/chat",
        "/api/widget/feedback",
        "/api/widget/health",
        "/chatbot-widget.min.js",
    ],
)
def test_widget_route_classification(path):
    assert is_widget_route(path) is True
    assert is_admin_route(path) is False


@pytest.mark.parametrize(
    "path",
    [
        "/api/admin/analytics",
        "/api/admin/documents",
        "/api/admin/logs",
        "/api/admin/upload",
        "/admin",
        "/demo",
        "/docs",
        "/redoc",
        "/openapi.json",
    ],
)
def test_admin_route_classification(path):
    assert is_admin_route(path) is True
    assert is_widget_route(path) is False


def test_localhost_admin_access_succeeds(client):
    assert client.get("/admin").status_code == 200
    assert client.get("/api/admin/analytics").status_code == 200
    assert client.get("/api/admin/logs").status_code == 200


def test_remote_ip_rejected_on_admin_routes(remote_client):
    assert remote_client.get("/admin").status_code == 403
    assert remote_client.get("/api/admin/analytics").status_code == 403


@pytest.mark.parametrize(
    "header_name,header_val",
    [
        ("X-Forwarded-For", "203.0.113.195"),
        ("CF-Connecting-IP", "198.51.100.22"),
        ("True-Client-IP", "198.51.100.33"),
        ("X-Real-IP", "203.0.113.50"),
        ("Forwarded", "for=203.0.113.60"),
    ],
)
def test_anti_tunnel_headers_blocked_on_admin(client, header_name, header_val):
    assert client.get("/admin", headers={header_name: header_val}).status_code == 403
    assert client.get("/api/admin/analytics", headers={header_name: header_val}).status_code == 403


def test_anti_tunnel_blocks_schema_endpoints(client):
    assert client.get("/docs", headers={"X-Forwarded-For": "203.0.113.195"}).status_code == 403
    assert client.get("/openapi.json", headers={"CF-Connecting-IP": "203.0.113.195"}).status_code == 403


def test_public_widget_allows_tunnels_and_enforces_validation(client):
    with patch.object(rag_engine, "answer_query", return_value=MOCK_CHAT_RESPONSE):
        ok = client.post(
            "/api/widget/chat",
            headers={
                "X-Site-Key": settings.WIDGET_SITE_KEY,
                "X-Forwarded-For": "203.0.113.195",
                "CF-Connecting-IP": "203.0.113.195",
            },
            json={"query": "What are tuition payment deadlines?", "session_id": "sess-tunnel-test"},
        )
        assert ok.status_code == 200

        no_key = client.post(
            "/api/widget/chat",
            headers={"X-Forwarded-For": "203.0.113.195"},
            json={"query": "What are tuition payment deadlines?", "session_id": "sess-nokey"},
        )
        assert no_key.status_code == 403

        oversized = client.post(
            "/api/widget/chat",
            headers={"X-Site-Key": settings.WIDGET_SITE_KEY},
            json={"query": "X" * 1500, "session_id": "sess-oversized"},
        )
        assert oversized.status_code in (400, 422)


def test_admin_cors_locked_to_localhost(client):
    local_opt = client.options(
        "/api/admin/analytics",
        headers={"Origin": "http://localhost:8000", "Access-Control-Request-Method": "GET"},
    )
    assert local_opt.status_code == 200
    assert "localhost" in local_opt.headers.get("Access-Control-Allow-Origin", "")

    evil_opt = client.options(
        "/api/admin/analytics",
        headers={"Origin": "https://malicious-attacker.edu", "Access-Control-Request-Method": "GET"},
    )
    assert evil_opt.status_code == 403

    evil_get = client.get(
        "/api/admin/analytics",
        headers={"Origin": "https://malicious-attacker.edu"},
    )
    assert evil_get.status_code == 403


def test_widget_cors_explicit_vs_wildcard(client, monkeypatch):
    monkeypatch.setattr(settings, "ALLOWED_WIDGET_ORIGIN", "https://official.university.edu")
    ok_opt = client.options(
        "/api/widget/chat",
        headers={"Origin": "https://official.university.edu", "Access-Control-Request-Method": "POST"},
    )
    assert ok_opt.status_code == 200
    assert ok_opt.headers.get("Access-Control-Allow-Origin") == "https://official.university.edu"
    assert ok_opt.headers.get("Access-Control-Allow-Credentials") == "true"

    bad_opt = client.options(
        "/api/widget/chat",
        headers={"Origin": "https://unauthorized-portal.com", "Access-Control-Request-Method": "POST"},
    )
    assert bad_opt.status_code == 403

    monkeypatch.setattr(settings, "ALLOWED_WIDGET_ORIGIN", "*")
    wildcard_opt = client.options(
        "/api/widget/chat",
        headers={"Origin": "https://any-site.com", "Access-Control-Request-Method": "POST"},
    )
    assert wildcard_opt.status_code == 200
    assert wildcard_opt.headers.get("Access-Control-Allow-Origin") == "*"
    assert "access-control-allow-credentials" not in {k.lower() for k in wildcard_opt.headers}


def test_minified_widget_bundle_contract():
    bundle_path = Path(__file__).resolve().parent.parent.parent / "frontend" / "chatbot-widget.min.js"
    assert bundle_path.exists()
    content = bundle_path.read_text(encoding="utf-8")
    assert "/api/widget" in content
    assert "X-Site-Key" in content
    assert "onerror=" not in content


def test_external_site_widget_end_to_end_flow(client, monkeypatch):
    monkeypatch.setattr(
        settings,
        "ALLOWED_WIDGET_ORIGIN",
        "https://ukm.edu.pk,https://www.ukm.edu.pk,https://*.ukm.edu.pk,http://localhost:8000,http://127.0.0.1:8000",
    )
    monkeypatch.setattr(settings, "TRUST_PROXY_HEADERS", True)

    for site_origin in ("https://ukm.edu.pk", "https://www.ukm.edu.pk", "https://admissions.ukm.edu.pk"):
        proxy_headers = {
            "Origin": site_origin,
            "X-Site-Key": settings.WIDGET_SITE_KEY,
            "CF-Connecting-IP": "198.51.100.42",
        }

        # 1. External site loads minified widget script and logo asset with CORP cross-origin
        js_res = client.get("/chatbot-widget.min.js", headers={"Origin": site_origin})
        assert js_res.status_code == 200
        assert js_res.headers.get("Cross-Origin-Resource-Policy") == "cross-origin"

        logo_res = client.get("/static/logo.png", headers={"Origin": site_origin})
        assert logo_res.status_code == 200
        assert logo_res.headers.get("Cross-Origin-Resource-Policy") == "cross-origin"

        # 2. Preflight OPTIONS and health check succeed
        opt_res = client.options(
            "/api/widget/chat",
            headers={"Origin": site_origin, "Access-Control-Request-Method": "POST"},
        )
        assert opt_res.status_code == 200
        assert opt_res.headers.get("Access-Control-Allow-Origin") == site_origin

        health_res = client.get("/api/widget/health", headers=proxy_headers)
        assert health_res.status_code == 200
        assert health_res.headers.get("Access-Control-Allow-Origin") == site_origin
        assert "Retry-After" in health_res.headers.get("Access-Control-Expose-Headers", "")

    # 3. Widget sends chat message and submits feedback from https://ukm.edu.pk
    ukm_headers = {
        "Origin": "https://ukm.edu.pk",
        "X-Site-Key": settings.WIDGET_SITE_KEY,
        "CF-Connecting-IP": "198.51.100.42",
    }
    with patch.object(rag_engine, "answer_query", return_value=MOCK_CHAT_RESPONSE):
        chat_res = client.post(
            "/api/widget/chat",
            headers=ukm_headers,
            json={"query": "What is the admission deadline?", "session_id": "site-sess-1"},
        )
        assert chat_res.status_code == 200
        assert chat_res.json()["answer"] == "Strict isolation verified."
        assert "X-RateLimit-Remaining" in chat_res.headers

    fb_res = client.post(
        "/api/widget/feedback",
        headers=ukm_headers,
        json={"session_id": "site-sess-1", "query": "What is the admission deadline?", "rating": 5, "is_resolved": True},
    )
    assert fb_res.status_code == 200
    assert fb_res.json()["status"] == "success"

    # 4. Lookalike or unauthorized domain stays blocked
    evil_res = client.get(
        "/api/widget/health",
        headers={"Origin": "https://evil-ukm.edu.pk", "X-Site-Key": settings.WIDGET_SITE_KEY},
    )
    assert evil_res.status_code == 403


