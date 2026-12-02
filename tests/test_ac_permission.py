"""AC2: non-authorized roles get HTTP 403."""

import pytest

from .conftest import MEMBER, SUPERVISOR_A1, SITE_A1, AUDITOR, headers


@pytest.mark.parametrize(
    "role,user,site",
    [
        ("member", MEMBER, None),
        ("sales_rep", MEMBER, SITE_A1),
        ("guest", MEMBER, None),
        ("", MEMBER, None),
    ],
)
def test_ac2_unauthorized_role_forbidden(client, role, user, site):
    resp = client.get(
        "/api/audit/events",
        headers=headers(role, user, site=site),
    )
    assert resp.status_code == 403, resp.text
    assert "not authorized" in resp.json()["detail"]


def test_ac2_authorized_roles_allowed(client):
    for role, user, site in [
        ("auditor", AUDITOR, None),
        ("system_admin", AUDITOR, None),
        ("ops_supervisor", SUPERVISOR_A1, SITE_A1),
    ]:
        resp = client.get("/api/audit/events", headers=headers(role, user, site=site))
        assert resp.status_code == 200, (role, resp.text)


def test_ac2_supervisor_without_site_forbidden(client):
    resp = client.get(
        "/api/audit/events",
        headers=headers("ops_supervisor", SUPERVISOR_A1, site=None),
    )
    assert resp.status_code == 403, resp.text


def test_ac2_forbidden_query_writes_no_audit_record(client, db_session):
    from app.models import AuditEvent

    before = db_session.query(AuditEvent).count()
    resp = client.get("/api/audit/events", headers=headers("member", MEMBER))
    assert resp.status_code == 403
    assert db_session.query(AuditEvent).count() == before
