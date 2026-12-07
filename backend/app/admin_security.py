"""
Strict Route Isolation & Localhost IP-Filtering Security
Pure ASGI middlewares enforcing strict segregation between the public-facing Widget API
(/api/widget/*) and the localhost-only Admin Dashboard (/admin/* and /api/admin/*)
with O(1) route classification and zero BaseHTTPMiddleware streaming overhead.
"""

import re
from typing import FrozenSet, Tuple
from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import settings
from app.security import is_origin_allowed

# Constant lookup sets for O(1) checks
LOCAL_SOCKET_IPS: FrozenSet[str] = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})

TUNNEL_PROXY_HEADERS: Tuple[str, ...] = (
    "x-forwarded-for",
    "cf-connecting-ip",
    "true-client-ip",
    "x-real-ip",
    "forwarded",
)

LOCAL_ORIGIN_REGEX = re.compile(r"^https?://(localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$", re.IGNORECASE)

_ADMIN_EXACT_PATHS: FrozenSet[str] = frozenset({
    "/",
    "/admin",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/demo",
    "/demo.html",
    "/analytics",
    "/logs",
    "/upload",
    "/documents",
    "/directory",
})

_ADMIN_PREFIXES: Tuple[str, ...] = (
    "/admin/",
    "/api/admin/",
    "/docs/",
    "/redoc/",
    "/analytics/",
    "/logs/",
    "/upload/",
    "/documents/",
    "/directory/",
    "/actions/",
    "/api/persona/",
)

_WIDGET_EXACT_PATHS: FrozenSet[str] = frozenset({
    "/chat",
    "/feedback",
    "/health",
    "/chatbot-widget.min.js",
    "/widget.js",
    "/widget.css",
    "/logo.png",
    "/favicon.ico",
})

_CACHEABLE_ASSET_PATHS: FrozenSet[str] = frozenset({
    "/chatbot-widget.min.js",
    "/widget.js",
    "/logo.png",
    "/static/logo.png",
})


def is_admin_route(path: str) -> bool:
    """Determines in O(1) if a request path targets admin, docs, or control APIs."""
    clean_path = path.rstrip("/") or "/"
    return clean_path in _ADMIN_EXACT_PATHS or clean_path.startswith(_ADMIN_PREFIXES)


def is_widget_route(path: str) -> bool:
    """Determines in O(1) if a request path belongs to the public widget API or assets."""
    clean_path = path.rstrip("/") or "/"
    return (
        clean_path in _WIDGET_EXACT_PATHS
        or clean_path.startswith("/api/widget/")
        or clean_path.startswith("/static/")
    )


class StrictAdminIpFilterMiddleware:
    """
    Pure ASGI middleware enforcing direct localhost-only socket connections on admin routes
    and rejecting public tunnel traffic.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if is_admin_route(path) and not is_widget_route(path):
            request = Request(scope)
            headers = request.headers

            for header_name in TUNNEL_PROXY_HEADERS:
                if header_name in headers and headers[header_name].strip():
                    resp = JSONResponse(
                        status_code=status.HTTP_403_FORBIDDEN,
                        content={
                            "detail": (
                                "Access denied: Admin dashboard is restricted strictly to direct local machine access (127.0.0.1 / ::1). "
                                f"Tunnel traffic containing '{header_name}' is blocked."
                            )
                        },
                    )
                    await resp(scope, receive, send)
                    return

            client_host = request.client.host if request.client else None
            if not client_host or client_host not in LOCAL_SOCKET_IPS:
                resp = JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={
                        "detail": (
                            f"Access denied: Remote address '{client_host}' is not authorized. "
                            "Admin dashboard is restricted strictly to local machine access (127.0.0.1 / ::1)."
                        )
                    },
                )
                await resp(scope, receive, send)
                return

        await self.app(scope, receive, send)


class ZoneIsolationCorsMiddleware:
    """
    Pure ASGI middleware enforcing separate, strict CORS policies for the public Widget API
    versus the localhost-only Admin Dashboard.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        method = scope.get("method", "GET").upper()
        request = Request(scope)
        origin = request.headers.get("origin")

        if is_widget_route(path):
            allowed_widget_origins = settings.widget_allowed_origins_list
            has_wildcard = "*" in allowed_widget_origins
            origin_allowed = True if has_wildcard else is_origin_allowed(origin or "", allowed_widget_origins)

            if method == "OPTIONS":
                if origin_allowed or not origin:
                    headers = {
                        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                        "Access-Control-Allow-Headers": "Content-Type, Accept, X-Site-Key, Authorization",
                        "Access-Control-Expose-Headers": "Retry-After, X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset",
                        "Access-Control-Max-Age": "86400",
                    }
                    if has_wildcard or not origin:
                        headers["Access-Control-Allow-Origin"] = "*"
                    else:
                        headers["Access-Control-Allow-Origin"] = origin
                        headers["Access-Control-Allow-Credentials"] = "true"
                        headers["Vary"] = "Origin"
                    resp = Response(status_code=200, headers=headers)
                    await resp(scope, receive, send)
                else:
                    resp = JSONResponse(
                        status_code=status.HTTP_403_FORBIDDEN,
                        content={"detail": f"Forbidden: Origin '{origin}' is not authorized by ALLOWED_WIDGET_ORIGIN."},
                    )
                    await resp(scope, receive, send)
                return

            async def send_widget(message: Message) -> None:
                if message["type"] == "http.response.start":
                    hdrs = MutableHeaders(scope=message)
                    if has_wildcard:
                        hdrs["Access-Control-Allow-Origin"] = "*"
                    elif origin_allowed and origin:
                        hdrs["Access-Control-Allow-Origin"] = origin
                        hdrs["Access-Control-Allow-Credentials"] = "true"
                        hdrs["Vary"] = "Origin"
                    hdrs["Access-Control-Expose-Headers"] = (
                        "Retry-After, X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset"
                    )
                await send(message)

            await self.app(scope, receive, send_widget)
            return

        if is_admin_route(path):
            is_local_origin = bool(origin and LOCAL_ORIGIN_REGEX.match(origin.strip()))

            if origin and not is_local_origin:
                resp = JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={"detail": "Forbidden: Cross-origin access to admin routes from external websites is blocked."},
                )
                await resp(scope, receive, send)
                return

            if method == "OPTIONS":
                headers = {
                    "Access-Control-Allow-Origin": origin if is_local_origin else "http://localhost:8000",
                    "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
                    "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Requested-With",
                    "Access-Control-Allow-Credentials": "true",
                    "Access-Control-Max-Age": "86400",
                }
                resp = Response(status_code=200, headers=headers)
                await resp(scope, receive, send)
                return

            async def send_admin(message: Message) -> None:
                if message["type"] == "http.response.start" and is_local_origin and origin:
                    hdrs = MutableHeaders(scope=message)
                    hdrs["Access-Control-Allow-Origin"] = origin
                    hdrs["Access-Control-Allow-Credentials"] = "true"
                await send(message)

            await self.app(scope, receive, send_admin)
            return

        await self.app(scope, receive, send)


class SecurityHeadersMiddleware:
    """
    Pure ASGI middleware attaching standard HTTP security headers to all responses,
    and cache headers for static widget assets.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        is_cacheable = path in _CACHEABLE_ASSET_PATHS
        is_widget_asset = is_cacheable or path.startswith("/static/")

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                hdrs = MutableHeaders(scope=message)
                hdrs["X-Content-Type-Options"] = "nosniff"
                hdrs["X-Frame-Options"] = "SAMEORIGIN"
                hdrs["Referrer-Policy"] = "strict-origin-when-cross-origin"
                if is_widget_asset:
                    hdrs["Cross-Origin-Resource-Policy"] = "cross-origin"
                if is_cacheable:
                    hdrs["Cache-Control"] = "public, max-age=3600"
            await send(message)

        await self.app(scope, receive, send_with_headers)
