"""Row-level data scope for audit queries.

* auditor / system_admin -> whole organization (org_id only).
* ops_supervisor         -> only its own business site (org_id + site_id).

Kept in a dedicated function so tests can prove the site filter is load
bearing (reverse control): disabling it must make the supervisor see records
that belong to other sites.
"""

from sqlalchemy.orm import Query

from .models import AuditEvent
from .security import Principal


def apply_scope(query: Query, principal: Principal) -> Query:
    query = query.filter(
        AuditEvent.org_id == principal.org_id,
        AuditEvent.deleted_at.is_(None),
    )
    if principal.role in ("ops_supervisor",):
        query = query.filter(AuditEvent.site_id == principal.site_id)
    return query
