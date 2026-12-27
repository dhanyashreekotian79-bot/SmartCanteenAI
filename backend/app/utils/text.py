"""Shared text and formatting utilities."""

import re


def slugify(value: str) -> str:
    """Convert display name to a clean URL-safe slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9\s-]", "", value).strip().lower()
    return re.sub(r"[-\s]+", "-", cleaned)
