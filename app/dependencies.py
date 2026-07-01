"""Shared FastAPI dependencies."""

from fastapi import Header, HTTPException, status

from app.config import settings
from app.database import get_db

# Re-export for convenience
__all__ = ["get_db", "get_idempotency_key"]


def get_idempotency_key(
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
) -> str | None:
    """Extract an optional idempotency key from the request header."""
    if idempotency_key is not None and len(idempotency_key) > 255:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Idempotency-Key header must not exceed 255 characters",
        )
    return idempotency_key
