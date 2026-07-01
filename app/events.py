"""Event logging service for audit trail and future integrations."""

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.approval import EventLog


def log_event(
    db: Session,
    event_type: str,
    aggregate_type: Optional[str] = None,
    aggregate_id: Optional[str] = None,
    payload: Optional[dict[str, Any]] = None,
) -> EventLog:
    """
    Persist an event for audit and future integration via event bus.

    WARNING: The caller MUST ensure `payload` contains NO secrets, tokens,
    emails, storage keys, signed URLs, provider URLs, or raw provider payloads.
    """
    sanitised = _sanitise_payload(payload) if payload else None

    event = EventLog(
        id=uuid.uuid4(),
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        payload=json.dumps(sanitised) if sanitised else None,
        created_at=datetime.now(timezone.utc),
    )
    db.add(event)
    db.commit()
    return event


def _sanitise_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Strip known sensitive fields from event payloads."""
    SENSITIVE_KEYS = {
        "token",
        "secret",
        "password",
        "email",
        "storage_key",
        "signed_url",
        "provider_url",
        "provider_payload",
        "credentials",
        "api_key",
    }
    return {k: v for k, v in payload.items() if k.lower() not in SENSITIVE_KEYS}
