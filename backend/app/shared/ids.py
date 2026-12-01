"""Canonical UUID helpers."""

from uuid import UUID, uuid4


def new_uuid() -> UUID:
    """Generate a new UUID v4 identifier."""
    return uuid4()
