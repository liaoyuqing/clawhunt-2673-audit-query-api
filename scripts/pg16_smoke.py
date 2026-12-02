"""Live smoke test against PostgreSQL 16.

Reads the datasource from PG16_URL (SQLAlchemy URL) so no credentials live in
the repository. Assumes the schema was created by 'alembic upgrade head'.
Exercises AC1 / AC2 / AC3 against the real database and then drops the table.

Run:
    set PG16_URL=<sqlalchemy-url>
    python scripts/pg16_smoke.py
"""

import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.db import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuditEvent  # noqa: E402

URL = os.environ.get("PG16_URL")
if not URL:
    print("PG16_URL not set")
    sys.exit(2)

engine = create_engine(URL, future=True)
Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

ORG_A = uuid.UUID("11111111-1111-1111-1111-111111111111")
SITE_A1 = uuid.UUID("aaaaaaaa-0000-0000-0000-000000000001")
SITE_A2 = uuid.UUID("aaaaaaaa-0000-0000-0000-000000000002")
AUDITOR = uuid.UUID("cccccccc-0000-0000-0000-0000000000a1")
SUPERVISOR = uuid.UUID("cccccccc-0000-0000-0000-0000000000a2")
MEMBER = uuid.UUID("cccccccc-0000-0000-0000-0000000000a3")
BASE = datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc)


def hdrs(role, user, site=None):
    h = {"X-User-Id": str(user), "X-Role": role, "X-Org-Id": str(ORG_A)}
    if site:
        h["X-Site-Id"] = str(site)
    return h


def main():
    with engine.begin() as conn:
        ver = conn.execute(text("select version()")).scalar()
        print("PG_VERSION:", ver.split(",")[0])
        try:
            ext = conn.execute(
                text("select extversion from pg_extension where extname='vector'")
            ).scalar()
            print("PGVECTOR:", ext)
        except Exception as exc:  # pragma: no cover
            print("PGVECTOR: n/a", exc)
        conn.execute(text("delete from audit_events"))

    s = Session()
    for i in range(6):
        s.add(AuditEvent(org_id=ORG_A, site_id=SITE_A1, created_by=AUDITOR,
                         created_at=BASE + timedelta(minutes=i),
                         updated_at=BASE + timedelta(minutes=i),
                         actor_user_id=AUDITOR, actor_role="staff", action="login",
                         object_type="member", object_id=f"a1-{i}",
                         sensitivity="internal", detail={"i": i}))
    for i in range(4):
        s.add(AuditEvent(org_id=ORG_A, site_id=SITE_A2, created_by=SUPERVISOR,
                         created_at=BASE + timedelta(minutes=50 + i),
                         updated_at=BASE + timedelta(minutes=50 + i),
                         actor_user_id=SUPERVISOR, actor_role="staff",
                         action="vip_card.issue", object_type="vip_card",
                         object_id=f"a2-{i}", sensitivity="confidential", detail={"i": i}))
    s.commit()

    def override():
        try:
            yield s
        finally:
            pass

    app.dependency_overrides[get_db] = override
    client = TestClient(app)
    try:
        # AC1
        r = client.get("/api/audit/events", params={"object_type": "vip_card"},
                       headers=hdrs("ops_supervisor", SUPERVISOR, SITE_A1))
        assert r.status_code == 200, r.text
        assert r.json()["items"] == [], r.text
        print("AC1_OK supervisor other-site empty ->", r.json()["page"])

        # AC2
        r = client.get("/api/audit/events", headers=hdrs("member", MEMBER))
        assert r.status_code == 403, r.text
        print("AC2_OK non-authorized 403")

        # AC3: the forbidden (403) call wrote nothing, so only AC1's query is logged.
        n1 = s.query(AuditEvent).filter(AuditEvent.action == "audit.query").count()
        assert n1 == 1, n1
        r = client.get("/api/audit/events", headers=hdrs("auditor", AUDITOR))
        assert r.status_code == 200, r.text
        n2 = s.query(AuditEvent).filter(AuditEvent.action == "audit.query").count()
        assert n2 == 2, n2
        print("AC3_OK audit.query rows 1 -> 2 (403 wrote none)")
    finally:
        app.dependency_overrides.clear()
        s.close()

    with engine.begin() as conn:
        conn.execute(text("drop table if exists audit_events"))
    print("SMOKE_RESULT: OK")


if __name__ == "__main__":
    main()