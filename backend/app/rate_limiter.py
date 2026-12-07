"""
IP-Based and Session-Based Sliding Window Rate Limiter
Prevents API flooding, denial-of-service, and resource exhaustion
on chat completion and widget endpoints with O(1) amortized sliding windows
and bounded memory.
"""

from collections import deque
import time
import threading
from typing import Deque, Dict, Optional, Tuple
from fastapi import Request, HTTPException, status
from app.config import settings

MAX_TRACKED_BUCKETS = 10000


def _prune_deque(dq: Deque[float], cutoff: float) -> None:
    """Removes expired timestamps from the front in O(1) amortized time."""
    while dq and dq[0] <= cutoff:
        dq.popleft()


def _prune_map(records: Dict[str, Deque[float]], cutoff: float, max_keys: int) -> None:
    """Evicts expired buckets and enforces a hard upper bound on tracked keys."""
    stale = [k for k, dq in records.items() if not dq or dq[-1] < cutoff]
    for k in stale:
        del records[k]

    # If still above hard cap (e.g. distributed spoofed session flood), evict oldest buckets
    if len(records) > max_keys:
        overflow = len(records) - max_keys
        oldest_keys = sorted(records, key=lambda k: records[k][-1] if records[k] else 0.0)[:overflow]
        for k in oldest_keys:
            del records[k]


class SlidingWindowRateLimiter:
    """
    Thread-safe sliding window rate limiter tracking session IDs, client IPs,
    and a global safety ceiling in bounded memory.
    """

    def __init__(
        self,
        max_requests_per_minute: int = 15,
        window_seconds: int = 60,
        ip_burst_multiplier: int = 2,
        max_global_requests_per_minute: int = 300,
    ):
        self.max_requests = max_requests_per_minute
        self.window_seconds = window_seconds
        self.max_ip_requests = max_requests_per_minute * ip_burst_multiplier
        self.max_global_requests = max_global_requests_per_minute

        self._ip_records: Dict[str, Deque[float]] = {}
        self._session_records: Dict[str, Deque[float]] = {}
        self._global_records: Deque[float] = deque()
        self._lock = threading.Lock()
        self._last_cleanup = time.time()

    def _cleanup_stale_records(self, now: float) -> None:
        """Removes stale buckets and caps memory growth."""
        cutoff = now - (self.window_seconds * 2)
        _prune_map(self._ip_records, cutoff, MAX_TRACKED_BUCKETS)
        _prune_map(self._session_records, cutoff, MAX_TRACKED_BUCKETS)

    def _build_limit_headers(self, limit: int, oldest: float, now: float) -> Tuple[int, Dict[str, str]]:
        retry_after = max(1, int(self.window_seconds - (now - oldest)))
        headers = {
            "X-RateLimit-Limit": str(limit),
            "X-RateLimit-Remaining": "0",
            "X-RateLimit-Reset": str(int(oldest + self.window_seconds)),
            "Retry-After": str(retry_after),
        }
        return retry_after, headers

    @staticmethod
    def get_client_ip(request: Request) -> str:
        """
        Extracts real client IP safely. Proxy forwarding headers are trusted ONLY when
        TRUST_PROXY_HEADERS=true AND the direct socket peer is in TRUSTED_PROXY_IPS.
        """
        socket_ip = request.client.host if (request.client and request.client.host) else "127.0.0.1"
        trusted_set = settings.trusted_proxy_ips_set

        if getattr(settings, "TRUST_PROXY_HEADERS", False) and socket_ip in trusted_set:
            cf_ip = request.headers.get("CF-Connecting-IP") or request.headers.get("True-Client-IP")
            if cf_ip and cf_ip.strip():
                return cf_ip.strip()

            real_ip = request.headers.get("X-Real-IP")
            if real_ip and real_ip.strip():
                return real_ip.strip()

            forwarded_for = request.headers.get("X-Forwarded-For")
            if forwarded_for:
                hops = [h.strip() for h in forwarded_for.split(",") if h.strip()]
                for hop in reversed(hops):
                    if hop not in trusted_set:
                        return hop
                if hops:
                    return hops[-1]

        return socket_ip

    def check(
        self,
        request: Request,
        session_id: Optional[str] = None,
    ) -> Tuple[bool, int, Dict[str, str]]:
        """
        Checks if the request is within rate limits for session ID, client IP, and global ceiling.
        Returns: (allowed, retry_after_seconds, headers)
        """
        now = time.time()
        client_ip = self.get_client_ip(request)
        clean_session = str(session_id).strip() if session_id else f"anon:{client_ip}"

        with self._lock:
            if now - self._last_cleanup > self.window_seconds:
                self._cleanup_stale_records(now)
                self._last_cleanup = now

            cutoff = now - self.window_seconds

            # 0. Global ceiling
            _prune_deque(self._global_records, cutoff)
            if len(self._global_records) >= self.max_global_requests:
                retry_after, headers = self._build_limit_headers(
                    self.max_global_requests, self._global_records[0], now
                )
                return False, retry_after, headers

            # 1. Session bucket check (do not allocate bucket until request passes)
            sess_dq = self._session_records.get(clean_session)
            if sess_dq is not None:
                _prune_deque(sess_dq, cutoff)
                if len(sess_dq) >= self.max_requests:
                    retry_after, headers = self._build_limit_headers(
                        self.max_requests, sess_dq[0], now
                    )
                    return False, retry_after, headers
                sess_count = len(sess_dq)
            else:
                sess_count = 0

            # 2. IP bucket check (do not allocate bucket until request passes)
            ip_dq = self._ip_records.get(client_ip)
            if ip_dq is not None:
                _prune_deque(ip_dq, cutoff)
                if len(ip_dq) >= self.max_ip_requests:
                    retry_after, headers = self._build_limit_headers(
                        self.max_ip_requests, ip_dq[0], now
                    )
                    return False, retry_after, headers
                ip_count = len(ip_dq)
            else:
                ip_count = 0

            # Evict proactively if tracking map is at capacity for a brand-new key
            if sess_dq is None and len(self._session_records) >= MAX_TRACKED_BUCKETS:
                _prune_map(self._session_records, cutoff, MAX_TRACKED_BUCKETS - 1)
            if ip_dq is None and len(self._ip_records) >= MAX_TRACKED_BUCKETS:
                _prune_map(self._ip_records, cutoff, MAX_TRACKED_BUCKETS - 1)

            # Request passed all checks -> record timestamp in O(1)
            self._global_records.append(now)
            if sess_dq is None:
                sess_dq = deque()
                self._session_records[clean_session] = sess_dq
            sess_dq.append(now)

            if ip_dq is None:
                ip_dq = deque()
                self._ip_records[client_ip] = ip_dq
            ip_dq.append(now)

            remaining = min(
                max(0, self.max_requests - sess_count - 1),
                max(0, self.max_ip_requests - ip_count - 1),
            )
            headers = {
                "X-RateLimit-Limit": str(self.max_requests),
                "X-RateLimit-Remaining": str(remaining),
                "X-RateLimit-Reset": str(int(now + self.window_seconds)),
            }
            return True, 0, headers

    def enforce(self, request: Request, session_id: Optional[str] = None) -> None:
        """Enforces the rate limit and raises HTTP 429 if exceeded."""
        allowed, retry_after, headers = self.check(request, session_id)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Maximum {self.max_requests} messages per minute. Please retry after {retry_after} seconds.",
                headers=headers,
            )


rate_limiter = SlidingWindowRateLimiter(
    max_requests_per_minute=settings.RATE_LIMIT_PER_MINUTE,
    ip_burst_multiplier=max(1, settings.RATE_LIMIT_BURST_PER_IP // max(1, settings.RATE_LIMIT_PER_MINUTE)),
    max_global_requests_per_minute=settings.RATE_LIMIT_GLOBAL_PER_MINUTE,
)
