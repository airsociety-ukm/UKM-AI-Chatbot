"""
Input Sanitization & XSS Prevention Utility
Strips malicious HTML, script tags, dangerous protocols, and event handlers
to prevent Cross-Site Scripting (XSS) in both the widget and admin dashboard logs.
"""

import re
from typing import Optional

# Precompiled regex patterns for performance
SCRIPT_TAG_PATTERN = re.compile(r"<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>", re.IGNORECASE)
STYLE_TAG_PATTERN = re.compile(r"<style\b[^<]*(?:(?!<\/style>)<[^<]*)*<\/style>", re.IGNORECASE)
DANGEROUS_TAGS_PATTERN = re.compile(
    r"<\/?(?:iframe|object|embed|form|input|button|svg|math|meta|link|base|applet|frame|frameset)\b[^>]*>",
    re.IGNORECASE
)
EVENT_HANDLER_PATTERN = re.compile(r"\bon\w+\s*=\s*(?:'[^']*'|\"[^\"]*\"|[^\s>]+)", re.IGNORECASE)
PROTOCOL_PATTERN = re.compile(r"(?:javascript|vbscript|data):[^\s\"'>]*", re.IGNORECASE)
ALL_TAGS_PATTERN = re.compile(r"<[^>]+>")
CONTROL_CHARS_PATTERN = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F-\x9F]")
WHITESPACE_PATTERN = re.compile(r"[ \t]+")
NEWLINES_PATTERN = re.compile(r"\n{3,}")


def sanitize_text(
    text: Optional[str],
    max_length: int = 1000,
    strip_all_html: bool = True
) -> str:
    """
    Sanitizes user input string against XSS, injection, and buffer overflows.
    """
    if not text:
        return ""

    raw = str(text).strip()

    # 1. Strip invisible control characters
    cleaned = CONTROL_CHARS_PATTERN.sub("", raw)

    # 2. Strip scripts and styles (including bodies)
    cleaned = SCRIPT_TAG_PATTERN.sub("", cleaned)
    cleaned = STYLE_TAG_PATTERN.sub("", cleaned)

    # 3. Strip dangerous tags
    cleaned = DANGEROUS_TAGS_PATTERN.sub("", cleaned)

    # 4. Strip inline event handlers and pseudo-protocols
    cleaned = EVENT_HANDLER_PATTERN.sub("", cleaned)
    cleaned = PROTOCOL_PATTERN.sub("", cleaned)

    # 5. Strip all remaining HTML tags
    if strip_all_html:
        cleaned = ALL_TAGS_PATTERN.sub("", cleaned)

    # 6. Normalize excessive whitespace while preserving single newlines
    cleaned = WHITESPACE_PATTERN.sub(" ", cleaned)
    cleaned = NEWLINES_PATTERN.sub("\n\n", cleaned)

    # 7. Truncate to maximum length
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip()

    return cleaned.strip()


def validate_prompt_length(prompt: str, max_length: int = 1000) -> None:
    """
    Validates that a prompt does not exceed the allowed maximum character limit.
    Raises ValueError if length exceeds max_length.
    """
    if prompt and len(prompt) > max_length:
        raise ValueError(
            f"Prompt exceeds maximum allowed length of {max_length} characters (received {len(prompt)})."
        )

