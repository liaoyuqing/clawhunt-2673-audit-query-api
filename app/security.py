"""Identity + role gates.

S2-IAM integration point: this module consumes identity that a trusted gateway
is expected to inject (X-User-Id / X-Role / X-Org-Id / X-Site-Id). In production
the gateway validates the S2-IAM access token and strips any caller-supplied
copies of these headers. For this work order the S2-IAM service itself is a
mock: the headers are trusted as-is and only their format is checked here.
"""

import uuid
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status

# Roles that may read audit events across the whole organization.
ORG_WIDE_ROLES = frozenset({"auditor", "system_admin"})
# Roles limited to their own business site (venue).
SITE_SCOPED_ROLES = frozenset({"ops_supervisor"})
# Union of roles allowed to call the audit query endpoint at all.
AUDIT_READER_ROLES = ORG_WIDE_ROLES | SITE_SCOPED_ROLES


@dataclass(frozen=True)
class Principal:
    user_id: uuid.UUID
    role: str
    org_id: uuid.UUID
    site_id: uuid.UUID | None


def _parse_uuid(value: str, field: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"invalid or missing identity header: {field}",
        )


def get_principal(
    x_user_id: str = Header(..., alias="X-User-Id"),
    x_role: str = Header(..., alias="X-Role"),
    x_org_id: str = Header(..., alias="X-Org-Id"),
    x_site_id: str | None = Header(default=None, alias="X-Site-Id"),
) -> Principal:
    role = (x_role or "").strip()
    site_id = _parse_uuid(x_site_id, "X-Site-Id") if x_site_id else None
    return Principal(
        user_id=_parse_uuid(x_user_id, "X-User-Id"),
        role=role,
        org_id=_parse_uuid(x_org_id, "X-Org-Id"),
        site_id=site_id,
    )


def require_audit_reader(
    principal: Principal = Depends(get_principal),
) -> Principal:
    """AC2: non-authorized roles are rejected with HTTP 403."""
    if principal.role not in AUDIT_READER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="role is not authorized to query audit events",
        )
    if principal.role in SITE_SCOPED_ROLES and principal.site_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="site-scoped role requires X-Site-Id",
        )
    return principal
