"""Localhost-only admin control API endpoints (/api/admin/*)."""

import asyncio
from pathlib import Path
from urllib.parse import unquote
from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.directory_router import directory_router
from app.models import (
    ActionResolveRequest,
    DirectoryTestRequest,
    KnowledgeBaseStats,
    PersonaConfigRequest,
    UploadResponse,
)
from app.persona_manager import persona_manager
from app.rag_engine import rag_engine
from app.storage import feedback_store, telemetry_store

router = APIRouter(prefix="/api/admin", tags=["Admin Control API"])

_VALID_UPLOAD_EXTS = frozenset({".txt", ".pdf", ".md"})
_MAX_UPLOAD_BYTES = 10 * 1024 * 1024


@router.post("/upload", response_model=UploadResponse)
async def admin_upload_endpoint(
    file: UploadFile = File(..., description="Upload university document (.txt, .pdf, .md)"),
):
    """Ingests university knowledge files into ChromaDB vector database (Localhost only)."""
    safe_filename = Path(file.filename or "uploaded_document").name
    ext = Path(safe_filename).suffix.lower()
    if ext not in _VALID_UPLOAD_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Allowed formats: {', '.join(sorted(_VALID_UPLOAD_EXTS))}",
        )
    try:
        content = await file.read()
        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty.",
            )
        if len(content) > _MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Uploaded file exceeds maximum allowed size of 10 MB.",
            )
        chunks_added = await asyncio.to_thread(
            rag_engine.ingest_document,
            filename=safe_filename,
            content_bytes=content,
        )
        total_chunks = rag_engine.get_cached_count()
        return UploadResponse(
            filename=safe_filename,
            file_type=ext.lstrip("."),
            chunks_added=chunks_added,
            total_chunks=total_chunks,
            message=f"Successfully indexed '{safe_filename}' into {chunks_added} chunks in ChromaDB.",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process and index document: {str(e)}",
        )


@router.get("/analytics")
async def admin_analytics_endpoint():
    """Returns aggregated resolution rate, CSAT, grounding precision, and action queue (Localhost only)."""
    query_logs = telemetry_store.list_all()
    feedback_logs = feedback_store.list_all()

    total_q = len(query_logs)
    grounded_q = sum(1 for item in query_logs if not item.get("is_fallback"))
    fallback_q = total_q - grounded_q

    total_fb = len(feedback_logs)
    resolved_fb = 0
    rating_sum = 0
    pending_actions = []
    for item in feedback_logs:
        if item.get("is_resolved"):
            resolved_fb += 1
        elif not item.get("action_taken"):
            pending_actions.append(item)
        rating_sum += item.get("rating", 5)

    return {
        "metrics": {
            "total_queries": total_q,
            "grounded_count": grounded_q,
            "fallback_count": fallback_q,
            "grounding_rate_pct": round((grounded_q / total_q) * 100, 1) if total_q > 0 else 100.0,
            "total_surveys": total_fb,
            "resolution_rate_pct": round((resolved_fb / total_fb) * 100, 1) if total_fb > 0 else 100.0,
            "avg_rating": round(rating_sum / total_fb, 1) if total_fb > 0 else 5.0,
            "pending_actions_count": len(pending_actions),
        },
        "pending_actions": pending_actions,
        "recent_feedbacks": feedback_logs[:25],
    }


@router.get("/logs")
async def admin_logs_endpoint(limit: int = 50):
    """Returns real-time conversation telemetry logs and performance metrics (Localhost only)."""
    query_logs = telemetry_store.list_all()
    total = len(query_logs)
    grounded = 0
    latency_sum = 0.0
    for item in query_logs:
        if not item.get("is_fallback"):
            grounded += 1
        latency_sum += item.get("latency_ms", 0.0)

    return {
        "metrics": {
            "total_queries": total,
            "grounded_count": grounded,
            "fallback_count": total - grounded,
            "grounding_rate_pct": round((grounded / total) * 100, 1) if total > 0 else 100.0,
            "avg_latency_ms": round(latency_sum / total, 1) if total > 0 else 0.0,
        },
        "logs": query_logs[: max(1, limit)],
    }


@router.delete("/logs")
async def admin_clear_logs_endpoint():
    """Clears query telemetry logs (Localhost only)."""
    await asyncio.to_thread(telemetry_store.clear)
    return {"status": "success", "message": "Telemetry logs cleared."}


@router.get("/documents", response_model=KnowledgeBaseStats)
async def admin_list_documents():
    """Lists currently indexed documents and chunk statistics in ChromaDB (Localhost only)."""
    stats = await asyncio.to_thread(rag_engine.get_stats)
    return KnowledgeBaseStats(**stats)


@router.delete("/documents/{filename:path}")
async def admin_delete_single_document(filename: str):
    """Deletes a specific document source and all its chunks from ChromaDB (Localhost only)."""
    clean_name = unquote(filename).strip()
    chunks_deleted = await asyncio.to_thread(rag_engine.delete_document, clean_name)
    return {
        "status": "success",
        "filename": clean_name,
        "chunks_deleted": chunks_deleted,
        "message": f"Deleted {chunks_deleted} chunks for '{clean_name}'",
    }


@router.delete("/documents")
async def admin_clear_documents():
    """Clears all indexed documents from ChromaDB (Localhost only)."""
    try:
        await asyncio.to_thread(rag_engine.reset_collection)
        return {"status": "success", "message": "Knowledge base cleared successfully."}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reset collection: {str(e)}",
        )


@router.post("/actions/{feedback_id}/resolve")
async def admin_resolve_action_item(feedback_id: str, body: ActionResolveRequest):
    """Marks an unresolved student survey issue as resolved by administrator (Localhost only)."""

    def _mark_resolved(item: dict) -> None:
        item["action_taken"] = True
        item["action_note"] = body.action_note

    if await asyncio.to_thread(
        feedback_store.update_where,
        lambda item: item.get("id") == feedback_id,
        _mark_resolved,
    ):
        return {"status": "success", "message": f"Action marked resolved for '{feedback_id}'"}
    raise HTTPException(status_code=404, detail="Feedback entry not found")


@router.get("/directory")
async def admin_get_directory():
    """Returns the static department routing directory used for fallbacks (Localhost only)."""
    return directory_router.directory_data


@router.post("/directory/test")
async def admin_test_directory_intent(body: DirectoryTestRequest):
    """Tests a query against the static directory router in isolation (Localhost only)."""
    fallback_text, dept_info = directory_router.route_query(body.query)
    return {
        "query": body.query,
        "matched": dept_info is not None,
        "department": dept_info,
        "fallback_response": fallback_text,
    }


@router.get("/persona/config")
async def admin_get_persona_config():
    """Returns current chatbot interaction style and persona configuration (Localhost only)."""
    return persona_manager.config


@router.post("/persona/config")
async def admin_update_persona_config(persona_data: PersonaConfigRequest):
    """Updates chatbot persona, tone, response length, and custom prompts (Localhost only)."""
    await asyncio.to_thread(persona_manager.save_config, persona_data.model_dump(exclude_none=True))
    return {
        "status": "success",
        "message": "Persona configuration updated",
        "config": persona_manager.config,
    }
