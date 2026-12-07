"""FastAPI application entrypoint, security middleware stack, and static frontend mounting."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional
import anyio
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.admin_security import (
    SecurityHeadersMiddleware,
    StrictAdminIpFilterMiddleware,
    ZoneIsolationCorsMiddleware,
)
from app.config import settings
from app.rag_engine import rag_engine
from app.routers import admin, widget


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Expand worker thread pool so concurrent remote requests never starve on blocking I/O
    limiter = anyio.to_thread.current_default_thread_limiter()
    limiter.total_tokens = max(limiter.total_tokens, settings.THREAD_POOL_TOKENS)
    try:
        yield
    finally:
        rag_engine.close()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "RAG-Powered University AI Assistant API with route-isolated Public Widget API "
        "and Localhost-Only Admin Control Hub.\n\n"
        "Developed by: AIR Society (AI Research Society), University of Kamalia\n"
        "President & Lead Architect: Abdullah Shami | Vice President & Co-Lead: Asad Kamal"
    ),
    contact={
        "name": "AIR Society — University of Kamalia",
        "url": "https://ukm.edu.pk",
        "email": "info@ukm.edu.pk",
    },
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(StrictAdminIpFilterMiddleware)
app.add_middleware(ZoneIsolationCorsMiddleware)

app.include_router(widget.router)
app.include_router(admin.router)

FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"


def _serve_frontend_file(
    *candidates: str,
    media_type: Optional[str] = None,
    cache_control: Optional[str] = None,
) -> FileResponse:
    headers = {"Cache-Control": cache_control} if cache_control else None
    for name in candidates:
        target = FRONTEND_DIR / name
        if target.exists():
            return FileResponse(target, media_type=media_type, headers=headers)
    raise HTTPException(status_code=404, detail=f"{candidates[0]} not found")


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/chatbot-widget.min.js", tags=["Widget Integration"])
    async def serve_minified_widget_script():
        """Serves the minified standalone production widget bundle."""
        return _serve_frontend_file(
            "chatbot-widget.min.js",
            "widget.js",
            media_type="application/javascript",
            cache_control="public, max-age=3600",
        )

    @app.get("/widget.js", tags=["Widget Integration"])
    async def serve_widget_script():
        """Serves the unminified widget source script."""
        return _serve_frontend_file(
            "widget.js",
            media_type="application/javascript",
            cache_control="public, max-age=3600",
        )

    @app.get("/logo.png", tags=["Assets"])
    async def serve_logo():
        return _serve_frontend_file(
            "logo.png",
            media_type="image/png",
            cache_control="public, max-age=3600",
        )

    @app.get("/favicon.ico", include_in_schema=False)
    async def serve_favicon():
        logo_file = FRONTEND_DIR / "logo.png"
        if logo_file.exists():
            return FileResponse(logo_file, media_type="image/png")
        return Response(status_code=204)

    @app.get("/admin", tags=["Admin Dashboard"])
    @app.get("/admin/", tags=["Admin Dashboard"])
    @app.get("/", tags=["Admin Dashboard"])
    async def serve_admin_dashboard():
        """Serves the University Control & Monitoring Hub (Localhost only)."""
        return _serve_frontend_file("index.html")
