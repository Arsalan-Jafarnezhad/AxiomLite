"""Compact UUID-v7 keys and their human-readable representation."""

from __future__ import annotations

import re
from uuid import uuid7

_HEX_KEY_RE = re.compile(r"^[0-9a-f]{32}$", re.IGNORECASE)


def generate_compact_key() -> str:
    """Return a UUID-v7 key in its database representation (32 hex chars)."""
    return uuid7().hex


def normalize_key(value: str) -> str:
    """Normalize a valid grouped or compact UUID key for database lookups."""
    raw = str(value).strip().replace("-", "").lower()
    return raw if _HEX_KEY_RE.fullmatch(raw) else str(value)


def format_key(value: str | None) -> str:
    """Format a compact UUID key as eight groups of four characters."""
    if value is None:
        return ""

    raw = normalize_key(str(value))
    if not _HEX_KEY_RE.fullmatch(raw):
        return str(value)

    return "-".join(raw[index:index + 4] for index in range(0, 32, 4))
