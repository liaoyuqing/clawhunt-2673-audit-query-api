"""Opaque cursor encoding for keyset pagination on (created_at, id)."""

import base64
import binascii
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def encode_cursor(created_at: datetime, event_id: uuid.UUID) -> str:
    raw = f"{_to_utc(created_at).isoformat()}|{event_id}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii").rstrip("=")


def decode_cursor(token: str) -> tuple[datetime, uuid.UUID]:
    try:
        padded = token + "=" * (-len(token) % 4)
        raw = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        ts_part, id_part = raw.split("|", 1)
        return _to_utc(datetime.fromisoformat(ts_part)), uuid.UUID(id_part)
    except (ValueError, binascii.Error, UnicodeDecodeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="invalid cursor",
        )
