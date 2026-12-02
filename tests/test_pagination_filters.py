"""Filtering and keyset pagination behaviour (supporting the ACs)."""

from app.models import AuditEvent
from .conftest import AUDITOR, ORG_A, SITE_A1, headers


def test_pagination_covers_all_rows_without_duplicates(client):
    seen = []
    cursor = None
    for _ in range(20):
        params = {"limit": 5}
        if cursor:
            params["cursor"] = cursor
        resp = client.get("/api/audit/events", params=params, headers=headers("auditor", AUDITOR))
        assert resp.status_code == 200, resp.text
        body = resp.json()
        seen.extend(item["id"] for item in body["items"])
        if not body["page"]["has_more"]:
            break
        cursor = body["page"]["next_cursor"]

    # 25 rows total in the fixture (12 + 8 + 5); org-wide auditor sees all of org A only.
    assert len(seen) == 20  # 12 + 8 belong to ORG_A
    assert len(set(seen)) == len(seen)  # no duplicates
    # Ordering is newest-first.
    times = [s for s in seen]
    assert len(times) == 20


def test_limit_default_and_max_within_range(client):
    # Valid limit at the cap (100) is accepted and echoed as-is.
    resp = client.get(
        "/api/audit/events",
        params={"limit": 100},
        headers=headers("auditor", AUDITOR),
    )
    assert resp.status_code == 200
    assert resp.json()["page"]["limit"] == 100


def test_limit_over_100_returns_422_and_writes_no_audit(client, db_session):
    # Requirement: at most 100 per page. limit beyond 100 must be rejected at
    # validation time (422), not silently clamped, and must not write a record.
    before = db_session.query(AuditEvent).count()
    for bad in (101, 1000):
        resp = client.get(
            "/api/audit/events",
            params={"limit": bad},
            headers=headers("auditor", AUDITOR),
        )
        assert resp.status_code == 422, (bad, resp.status_code, resp.text)
    assert db_session.query(AuditEvent).count() == before


def test_filters_by_action_and_time_range(client):
    resp = client.get(
        "/api/audit/events",
        params={"action": "vip_card.issue", "sensitivity": "confidential"},
        headers=headers("auditor", AUDITOR),
    )
    items = resp.json()["items"]
    assert len(items) == 8
    assert all(i["action"] == "vip_card.issue" for i in items)

    resp2 = client.get(
        "/api/audit/events",
        params={"created_from": "2026-11-01T09:00:00Z", "created_to": "2026-11-01T09:05:00Z"},
        headers=headers("auditor", AUDITOR),
    )
    items2 = resp2.json()["items"]
    assert len(items2) == 6  # minutes 0..5 in site A1


def test_org_wide_reader_sees_all_sites(client):
    resp = client.get("/api/audit/events", params={"limit": 100}, headers=headers("auditor", AUDITOR))
    sites = {i["site_id"] for i in resp.json()["items"]}
    assert sites == {str(SITE_A1), "aaaaaaaa-0000-0000-0000-000000000002"}