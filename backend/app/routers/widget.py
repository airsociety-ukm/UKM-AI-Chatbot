"""Public widget API endpoints (/api/widget/* and legacy compatibility aliases)."""

import asyncio
from datetime import datetime
import time
import uuid
from fastapi import APIRouter, HTTPException, Request, Response, status

from app.config import settings
from app.directory_router import directory_router
from app.models import ChatRequest, ChatResponse, FeedbackRequest, HealthResponse
from app.rag_engine import rag_engine
from app.rate_limiter import rate_limiter
from app.security import verify_widget_request
from app.storage import feedback_store, telemetry_store

router = APIRouter()


async def handle_widget_chat(
    request_body: ChatRequest,
    raw_request: Request,
    res: Response,
) -> ChatResponse:
    """Hardened chat completion handler with site-key, origin, rate-limit, and RAG fallback."""
    verify_widget_request(raw_request)

    allowed, retry_after, rl_headers = rate_limiter.check(
        raw_request,
        session_id=request_body.session_id,
    )
    for header_name, header_val in rl_headers.items():
        res.headers[header_name] = header_val

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Rate limit exceeded. Maximum {settings.RATE_LIMIT_PER_MINUTE} messages per minute. "
                f"Please retry after {retry_after} seconds."
            ),
            headers={"Retry-After": str(retry_after)},
        )

    start_time = time.time()
    try:
        response_data = await asyncio.to_thread(
            rag_engine.answer_query,
            query=request_body.query,
            history=request_body.history,
        )
    except Exception as e:
        print(f"Chat execution error: {e}")
        fallback_text, dept_info = directory_router.route_query(request_body.query)
        response_data = ChatResponse(
            answer=fallback_text,
            is_fallback=True,
            routed_department=dept_info,
            sources=[],
            model_used="system-fallback-handler",
        )

    latency_ms = round((time.time() - start_time) * 1000, 1)

    await asyncio.to_thread(
        telemetry_store.prepend,
        {
            "id": str(uuid.uuid4())[:8],
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "query": request_body.query,
            "answer": response_data.answer,
            "is_fallback": response_data.is_fallback,
            "routed_department": response_data.routed_department.name if response_data.routed_department else None,
            "sources_count": len(response_data.sources),
            "top_similarity": response_data.sources[0].similarity if response_data.sources else 0.0,
            "latency_ms": latency_ms,
            "model_used": response_data.model_used,
        },
    )

    return response_data


async def handle_widget_feedback(
    request_body: FeedbackRequest,
    raw_request: Request,
) -> dict:
    """Hardened feedback submission handler for the embedded widget."""
    verify_widget_request(raw_request)
    entry = {
        "id": str(uuid.uuid4())[:8],
        "session_id": request_body.session_id or f"sess-{str(uuid.uuid4())[:6]}",
        "query": request_body.query or "General Chat Inquiry",
        "rating": request_body.rating,
        "is_resolved": request_body.is_resolved,
        "feedback_text": request_body.feedback_text,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "action_taken": False,
        "action_note": None,
    }
    await asyncio.to_thread(feedback_store.prepend, entry)
    return {"status": "success", "message": "Feedback recorded", "feedback_id": entry["id"]}


async def build_widget_health_response(raw_request: Request) -> HealthResponse:
    """Shared widget health handler in O(1) using cached chunk count."""
    verify_widget_request(raw_request)
    total_chunks = await asyncio.to_thread(rag_engine.get_cached_count)
    return HealthResponse(
        status="healthy",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        llm_configured=rag_engine.is_api_key_valid(),
        llm_model=rag_engine.get_active_model_name(),
        total_knowledge_chunks=total_chunks,
        developed_by="AIR Society, University of Kamalia (President: Abdullah Shami | VP: Asad Kamal)",
    )


@router.post("/api/widget/chat", response_model=ChatResponse, tags=["Widget API"])
async def widget_chat_endpoint(request_body: ChatRequest, raw_request: Request, response: Response):
    """Public chat completion endpoint for the embedded chatbot widget."""
    return await handle_widget_chat(request_body, raw_request, response)


@router.post("/api/widget/feedback", tags=["Widget API"])
async def widget_feedback_endpoint(request_body: FeedbackRequest, raw_request: Request):
    """Public survey/feedback submission endpoint for the embedded chatbot widget."""
    return await handle_widget_feedback(request_body, raw_request)


@router.get("/api/widget/health", response_model=HealthResponse, tags=["Widget API"])
async def widget_health_endpoint(raw_request: Request):
    """Public connectivity health check endpoint for the embedded chatbot widget."""
    return await build_widget_health_response(raw_request)


@router.post("/chat", response_model=ChatResponse, include_in_schema=False)
async def legacy_chat_endpoint(request_body: ChatRequest, raw_request: Request, response: Response):
    return await handle_widget_chat(request_body, raw_request, response)


@router.post("/feedback", include_in_schema=False)
async def legacy_feedback_endpoint(request_body: FeedbackRequest, raw_request: Request):
    return await handle_widget_feedback(request_body, raw_request)


@router.get("/health", response_model=HealthResponse, include_in_schema=False)
async def legacy_health_check(raw_request: Request):
    return await build_widget_health_response(raw_request)
