import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Index, JSON, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AuditEvent(Base):
    """A single audit log record.

    Follows the shared convention: id(UUID), org_id, site_id, created_at,
    created_by, updated_at, deleted_at (soft delete). Amounts are not relevant
    here; timestamps are stored as timezone-aware UTC.
    """

    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True, nullable=False
    )
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None
    )

    # Audit payload.
    actor_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    actor_role: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    object_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    object_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    sensitivity: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    detail: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    __table_args__ = (
        Index(
            "ix_audit_events_org_site_created",
            "org_id",
            "site_id",
            "created_at",
        ),
    )
