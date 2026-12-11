from __future__ import annotations

import json
import os
import re
from typing import Any

REDACTED = "[REDACTED]"

SENSITIVE_KEY_TOKENS = (
    "password",
    "passwd",
    "pwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "set-cookie",
    "jwt",
    "credit_card",
    "card_number",
    "iban",
    "cvv",
    "ssn",
    "csrf",
    "private_key",
    "access_key",
    "session_id",
)

_REGEX_SCRUBBERS: list[tuple[re.Pattern[str], str]] = [
    # Bearer / Basic auth tokens
    (re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9\-._~+/]+=*"), r"\1 [REDACTED]"),
    # JWT tokens
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"), "[REDACTED_JWT]"),
    # Hub / common API keys
    (re.compile(r"\b(hub_api_sec_|sk_live_|sk_test_|pk_live_|ghp_|xoxb-)[A-Za-z0-9_\-]{8,}\b"), r"\1[REDACTED]"),
    # Database / DSN URLs with credentials
    (re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://)([^/\s:@]+):([^/\s@]+)@"), r"\1[REDACTED]:[REDACTED]@"),
    # Email addresses
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
]

MAX_STACKTRACE_BYTES = 16 * 1024
MAX_MESSAGE_LENGTH = 2000
MAX_CONTEXT_BYTES = 8 * 1024


def is_sensitive_key(key: str) -> bool:
    low = str(key or "").strip().lower()
    if not low:
        return False
    return any(tok in low for tok in SENSITIVE_KEY_TOKENS)


def normalize_path(path: str, root_dir: str | None = None) -> str:
    """Convertit un chemin absolu serveur en chemin relatif portable."""
    if not path:
        return ""
    norm = str(path).replace("\\", "/")
    if root_dir:
        root_norm = os.path.abspath(root_dir).replace("\\", "/").rstrip("/") + "/"
        if norm.startswith(root_norm):
            return norm[len(root_norm):]
    for marker in ("/modules/", "/core/", "/base/"):
        idx = norm.find(marker)
        if idx != -1:
            return norm[idx + 1:]
    return norm


def scrub_text(text: str | None, root_dir: str | None = None, max_length: int = MAX_MESSAGE_LENGTH) -> str:
    if text is None:
        return ""
    s = str(text)
    if root_dir:
        root_norm = os.path.abspath(root_dir).replace("\\", "/").rstrip("/")
        s = s.replace(root_norm + "/", "").replace(root_norm + "\\", "")
    for pattern, repl in _REGEX_SCRUBBERS:
        s = pattern.sub(repl, s)
    if max_length and len(s) > max_length:
        s = s[: max_length - 15] + "...[TRUNCATED]"
    return s


def scrub_stacktrace(stacktrace: str | None, root_dir: str | None = None) -> str:
    if not stacktrace:
        return ""
    cleaned = scrub_text(stacktrace, root_dir=root_dir, max_length=MAX_STACKTRACE_BYTES)
    return cleaned


def _scrub_value(value: Any, root_dir: str | None = None, depth: int = 0) -> Any:
    if depth > 6:
        return "[MAX_DEPTH]"
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return scrub_text(value, root_dir=root_dir, max_length=500)
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in list(value.items())[:50]:
            ks = str(k)
            if is_sensitive_key(ks):
                out[ks] = REDACTED
            else:
                out[ks] = _scrub_value(v, root_dir=root_dir, depth=depth + 1)
        return out
    if isinstance(value, (list, tuple, set)):
        return [_scrub_value(item, root_dir=root_dir, depth=depth + 1) for item in list(value)[:30]]
    return scrub_text(repr(value), root_dir=root_dir, max_length=300)


def scrub_mapping(data: dict[str, Any] | None, root_dir: str | None = None) -> dict[str, Any]:
    if not isinstance(data, dict):
        return {}
    cleaned = _scrub_value(data, root_dir=root_dir, depth=0)
    if not isinstance(cleaned, dict):
        return {}
    try:
        serialized = json.dumps(cleaned, ensure_ascii=False, default=str)
        if len(serialized.encode("utf-8")) > MAX_CONTEXT_BYTES:
            return {
                "_truncated": True,
                "preview": serialized[: MAX_CONTEXT_BYTES // 2] + "...[TRUNCATED]",
            }
    except Exception:
        return {"_error": "unserializable_context"}
    return cleaned
