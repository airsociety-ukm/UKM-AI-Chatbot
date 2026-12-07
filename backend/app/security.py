"""
Lightweight Site-Key & Origin Verification
Ensures that widget API endpoints (/api/widget/* and /chat) are only accessed
by authorized institutional web pages embedding the official chatbot widget.
"""

from urllib.parse import urlparse
from typing import List
from fastapi import Request, HTTPException, status
from app.config import settings


def verify_site_key(request: Request) -> None:
    """
    Verifies that the request provides the required public X-Site-Key header.
    Protects compute resources and prevents unauthorized direct API scraping.
    """
    configured_key = (getattr(settings, "WIDGET_SITE_KEY", "") or "").strip()
    if not configured_key:
        return  # Site key verification disabled if not configured

    # Check header (case-insensitive in HTTP headers) or query param
    provided_key = request.headers.get("X-Site-Key")
    if not provided_key:
        provided_key = request.query_params.get("site_key")

    if not provided_key or provided_key.strip() != configured_key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Invalid or missing X-Site-Key header. Requests must originate from the authorized institutional chatbot widget."
        )


def is_origin_allowed(origin: str, allowed_origins: List[str]) -> bool:
    """
    Validates an Origin URL against an allowlist using strict URL parsing.
    Wildcard subdomains (e.g. '*.ukm.edu.pk' or 'https://*.ukm.edu.pk') require a
    leading dot boundary so lookalike domains like 'evil-ukm.edu.pk' cannot match.
    """
    if "*" in allowed_origins:
        return True
    if not origin or not origin.strip():
        return False

    try:
        parsed = urlparse(origin.strip())
    except Exception:
        return False

    scheme = (parsed.scheme or "").lower()
    hostname = (parsed.hostname or "").lower()
    if scheme not in ("http", "https") or not hostname:
        return False

    clean_origin = f"{scheme}://{parsed.netloc.lower()}"

    for allowed in allowed_origins:
        norm_allowed = allowed.strip().rstrip("/").lower()
        if not norm_allowed:
            continue
        if norm_allowed == clean_origin:
            return True
        if norm_allowed.startswith("*."):
            domain_part = norm_allowed[2:].lstrip(".")
            if domain_part and hostname.endswith("." + domain_part):
                return True
        elif "://*." in norm_allowed:
            allowed_scheme, domain_part = norm_allowed.split("://*.", 1)
            domain_part = domain_part.lstrip(".")
            if scheme == allowed_scheme and domain_part and hostname.endswith("." + domain_part):
                return True

    return False


def verify_origin(request: Request) -> None:
    """
    Verifies that the request originates from an authorized domain or portal.
    Checks the Origin and Referer headers against WIDGET_ALLOWED_ORIGINS.
    """
    allowed_origins = settings.widget_allowed_origins_list

    # If wildcard is allowed, permit all origins
    if "*" in allowed_origins:
        return

    # Extract origin from Origin header or Referer
    origin = request.headers.get("Origin")
    if not origin:
        # Allow browser-enforced same-origin requests even if privacy settings strip Referer
        if (request.headers.get("Sec-Fetch-Site") or "").strip().lower() == "same-origin":
            return
        referer = request.headers.get("Referer")
        if referer:
            try:
                parsed = urlparse(referer)
                if parsed.scheme and parsed.netloc:
                    origin = f"{parsed.scheme}://{parsed.netloc}"
            except Exception:
                pass

    if not is_origin_allowed(origin or "", allowed_origins):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Forbidden: Origin '{origin or 'unknown'}' is not authorized to communicate with this institutional assistant."
        )


def verify_widget_request(request: Request) -> None:
    """
    Combined security check verifying both site key and origin.
    Used as a pre-flight security check on all widget endpoints.
    """
    verify_site_key(request)
    verify_origin(request)

