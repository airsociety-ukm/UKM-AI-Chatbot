"""Integration tests for localhost-only admin CRUD, analytics, feedback, and persona APIs."""


def test_admin_document_upload_list_delete_and_reset(client, isolated_chroma):
    bad_ext = client.post(
        "/api/admin/upload",
        files={"file": ("malware.exe", b"binary", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    empty = client.post(
        "/api/admin/upload",
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert empty.status_code == 400

    ok = client.post(
        "/api/admin/upload",
        files={
            "file": (
                "hostel_rules.txt",
                b"# Hostel Guidelines\nHostel allotment requires a valid student ID card and paid challan.",
                "text/plain",
            )
        },
    )
    assert ok.status_code == 200
    assert ok.json()["chunks_added"] >= 1

    listed = client.get("/api/admin/documents")
    assert listed.status_code == 200
    assert any(d["source_name"] == "hostel_rules.txt" for d in listed.json()["documents"])

    deleted = client.delete("/api/admin/documents/hostel_rules.txt")
    assert deleted.status_code == 200
    assert deleted.json()["chunks_deleted"] >= 1

    cleared = client.delete("/api/admin/documents")
    assert cleared.status_code == 200
    assert client.get("/api/admin/documents").json()["total_chunks"] == 0


def test_admin_analytics_feedback_resolution_and_logs(client, isolated_stores):
    isolated_stores["feedback"].prepend(
        {
            "id": "fb-test-1",
            "session_id": "s1",
            "query": "How to apply for hostel?",
            "rating": 2,
            "is_resolved": False,
            "feedback_text": "Needed clearer hostel dates",
            "timestamp": "2026-11-30 12:00:00",
            "action_taken": False,
            "action_note": None,
        }
    )

    analytics = client.get("/api/admin/analytics")
    assert analytics.status_code == 200
    assert analytics.json()["metrics"]["pending_actions_count"] == 1

    resolve = client.post(
        "/api/admin/actions/fb-test-1/resolve",
        json={"action_note": "Updated hostel guide"},
    )
    assert resolve.status_code == 200

    analytics_after = client.get("/api/admin/analytics")
    assert analytics_after.json()["metrics"]["pending_actions_count"] == 0

    missing = client.post("/api/admin/actions/unknown-id/resolve", json={"action_note": "none"})
    assert missing.status_code == 404

    isolated_stores["telemetry"].prepend(
        {
            "id": "log-1",
            "timestamp": "2026-11-30 12:01:00",
            "query": "Test query",
            "answer": "Test answer",
            "is_fallback": False,
            "routed_department": None,
            "sources_count": 1,
            "top_similarity": 0.9,
            "latency_ms": 12.0,
            "model_used": "test",
        }
    )
    assert client.get("/api/admin/logs?limit=10").json()["metrics"]["total_queries"] == 1
    assert client.delete("/api/admin/logs").status_code == 200
    assert client.get("/api/admin/logs?limit=10").json()["metrics"]["total_queries"] == 0


def test_admin_directory_and_persona_endpoints(client):
    dir_res = client.get("/api/admin/directory")
    assert dir_res.status_code == 200
    assert "departments" in dir_res.json()

    test_res = client.post("/api/admin/directory/test", json={"query": "tuition fee challan"})
    assert test_res.status_code == 200
    assert test_res.json()["matched"] is True

    upd = client.post(
        "/api/admin/persona/config",
        json={
            "tone": "academic",
            "response_length": "detailed",
            "strictness": "guided",
            "greeting": "Welcome to UKM.",
            "fallback_message": "Contact Registrar.",
            "custom_system_prompt": "",
        },
    )
    assert upd.status_code == 200
    cfg = client.get("/api/admin/persona/config").json()
    assert cfg["tone"] == "academic"
    assert cfg["response_length"] == "detailed"
    assert cfg["strictness"] == "guided"

