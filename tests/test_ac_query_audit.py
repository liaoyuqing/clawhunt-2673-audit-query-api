"""AC3: every query appends exactly one action='audit.query' record."""

from app.models import AuditEvent
from .conftest import AUDITOR, SUPERVISOR_A1, SITE_A1, headers


def _audit_query_rows(db):
    return db.query(AuditEvent).filter(AuditEvent.action == "audit.query").all()


def test_ac3_one_record_per_query(client, db_session):
    assert len(_audit_query_rows(db_session)) == 0
    for n in range(1, 4):
        resp = client.get("/api/audit/events", headers=headers("auditor", AUDITOR))
        assert resp.status_code == 200
        rows = _audit_query_rows(db_session)
        assert len(rows) == n
        latest = rows[-1]
        assert latest.actor_user_id == AUDITOR
        assert latest.actor_role == "auditor"
        assert latest.sensitivity == "internal"


def test_ac3_filters_are_captured(client, db_session):
    resp = client.get(
        "/api/audit/events",
        params={"action": "login", "sensitivity": "internal", "limit": 5},
        headers=headers("auditor", AUDITOR),
    )
    assert resp.status_code == 200
    latest = _audit_query_rows(db_session)[-1]
    assert latest.detail["filters"]["action"] == "login"
    assert latest.detail["filters"]["sensitivity"] == "internal"
    assert latest.detail["returned"] == len(resp.json()["items"])


def test_ac3_empty_page_still_audited(client, db_session):
    # A query that matches nothing must still produce an audit.query record.
    resp = client.get(
        "/api/audit/events",
        params={"object_type": "does_not_exist"},
        headers=headers("ops_supervisor", SUPERVISOR_A1, site=SITE_A1),
    )
    assert resp.status_code == 200
    assert resp.json()["items"] == []
    rows = _audit_query_rows(db_session)
    assert len(rows) == 1
    assert rows[0].detail["returned"] == 0
