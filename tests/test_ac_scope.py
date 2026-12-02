"""AC1: supervisor querying other sites returns an empty result."""

from app.models import AuditEvent
from .conftest import (
    ORG_A, SITE_A1, SITE_A2, SUPERVISOR_A1, headers,
)


def _query_count(db, action="audit.query"):
    return db.query(AuditEvent).filter(AuditEvent.action == action).count()


def test_ac1_supervisor_other_site_returns_empty(client, db_session):
    before = _query_count(db_session)
    # Supervisor of site A1 asks only for site A2's records (vip_card lives there).
    resp = client.get(
        "/api/audit/events",
        params={"object_type": "vip_card"},
        headers=headers("ops_supervisor", SUPERVISOR_A1, site=SITE_A1),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    # AC1: empty result — the 8 site-A2 records are invisible to an A1 supervisor.
    assert body["items"] == [], body["items"]
    assert body["page"]["returned"] == 0
    # AC3 cross-check: the empty query still wrote exactly one audit.query row.
    assert _query_count(db_session) == before + 1


def test_ac1_supervisor_sees_own_site_only(client, db_session):
    resp = client.get(
        "/api/audit/events",
        params={"limit": 100},
        headers=headers("ops_supervisor", SUPERVISOR_A1, site=SITE_A1),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    # All 12 visible rows belong to SITE_A1 (never A2, never org B).
    assert body["page"]["returned"] == 12
    assert {item["site_id"] for item in body["items"]} == {str(SITE_A1)}


def test_ac1_supervisor_cannot_read_other_org(client, db_session):
    resp = client.get(
        "/api/audit/events",
        headers=headers("ops_supervisor", SUPERVISOR_A1, site=SITE_A1),
    )
    items = resp.json()["items"]
    assert items and all(i["org_id"] == str(ORG_A) for i in items)
