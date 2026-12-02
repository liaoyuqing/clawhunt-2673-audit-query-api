"""GET /api/audit/events: filters, keyset pagination and query auditing."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from .audit_scope import apply_scope
from .config import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from .cursor import decode_cursor, encode_cursor
from .db import get_db
from .models import AuditEvent, utcnow
from .security import Principal, require_audit_reader

router = APIRouter(prefix="/api/audit", tags=["audit"])


def _record_query(
    db: Session,
    principal: Principal,
    filters: dict,
    returned: int,
) -> None:
    """AC3: every query appends exactly one action='audit.query' record."""
    db.add(
        AuditEvent(
            org_id=principal.org_id,
            # site_id is mandatory on the shared schema; for org-wide readers we
            # store the queried site when supplied, else zero-UUID as 'all sites'.
            site_id=principal.site_id or uuid.UUID(int=0),
            created_by=principal.user_id,
            actor_user_id=principal.user_id,
            actor_role=principal.role,
            action="audit.query",
            object_type="audit_event",
            object_id="audit_events",
            sensitivity="internal",
            detail={"filters": filters, "returned": returned},
        )
    )
    db.commit()


@router.get("/events")
def list_audit_events(
    response: Response,
    principal: Principal = Depends(require_audit_reader),
    db: Session = Depends(get_db),
    created_from: datetime | None = Query(default=None, alias="created_from"),
    created_to: datetime | None = Query(default=None, alias="created_to"),
    actor_user_id: uuid.UUID | None = Query(default=None),
    action: str | None = Query(default=None),
    object_type: str | None = Query(default=None),
    object_id: str | None = Query(default=None),
    sensitivity: str | None = Query(default=None),
    limit: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=1000),
    cursor: str | None = Query(default=None),
):
    limit = min(limit, MAX_PAGE_SIZE)

    stmt = select(AuditEvent)
    stmt = apply_scope(stmt, principal)

    if created_from is not None:
        stmt = stmt.where(AuditEvent.created_at >= _norm(created_from))
    if created_to is not None:
        stmt = stmt.where(AuditEvent.created_at <= _norm(created_to))
    if actor_user_id is not None:
        stmt = stmt.where(AuditEvent.actor_user_id == actor_user_id)
    if action is not None:
        stmt = stmt.where(AuditEvent.action == action)
    if object_type is not None:
        stmt = stmt.where(AuditEvent.object_type == object_type)
    if object_id is not None:
        stmt = stmt.where(AuditEvent.object_id == object_id)
    if sensitivity is not None:
        stmt = stmt.where(AuditEvent.sensitivity == sensitivity)

    if cursor:
        c_ts, c_id = decode_cursor(cursor)
        stmt = stmt.where(
            or_(
                AuditEvent.created_at < _norm(c_ts),
                and_(
                    AuditEvent.created_at == _norm(c_ts),
                    AuditEvent.id < c_id,
                ),
            )
        )

    # Newest first; id as a stable tiebreaker for identical timestamps.
    stmt = stmt.order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
    stmt = stmt.limit(limit + 1)

    rows = list(db.execute(stmt).scalars().all())
    has_more = len(rows) > limit
    page = rows[:limit]

    next_cursor = None
    if has_more and page:
        last = page[-1]
        next_cursor = encode_cursor(last.created_at, last.id)

    filters = {
        "created_from": created_from.isoformat() if created_from else None,
        "created_to": created_to.isoformat() if created_to else None,
        "actor_user_id": str(actor_user_id) if actor_user_id else None,
        "action": action,
        "object_type": object_type,
        "object_id": object_id,
        "sensitivity": sensitivity,
        "limit": limit,
        "cursor": cursor,
    }
    # AC3 runs on every call, including ones returning an empty page.
    _record_query(db, principal, filters, len(page))

    response.headers["X-Total-Basis"] = "cursor"
    return {
        "items": [_serialize(e) for e in page],
        "page": {
            "limit": limit,
            "returned": len(page),
            "has_more": has_more,
            "next_cursor": next_cursor,
        },
    }


def _norm(dt: datetime) -> datetime:
    from .cursor import _to_utc

    return _to_utc(dt)


def _serialize(e: AuditEvent) -> dict:
    from .cursor import _to_utc

    return {
        "id": str(e.id),
        "org_id": str(e.org_id),
        "site_id": str(e.site_id),
        "created_at": _to_utc(e.created_at).isoformat(),
        "created_by": str(e.created_by),
        "actor_user_id": str(e.actor_user_id),
        "actor_role": e.actor_role,
        "action": e.action,
        "object_type": e.object_type,
        "object_id": e.object_id,
        "sensitivity": e.sensitivity,
        "detail": e.detail,
    }