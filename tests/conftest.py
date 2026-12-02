import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuditEvent  # noqa: E402

# Fixed identifiers so tests and docs agree on the fixture world.
ORG_A = uuid.UUID("11111111-1111-1111-1111-111111111111")
ORG_B = uuid.UUID("22222222-2222-2222-2222-222222222222")
SITE_A1 = uuid.UUID("aaaaaaaa-0000-0000-0000-000000000001")
SITE_A2 = uuid.UUID("aaaaaaaa-0000-0000-0000-000000000002")
SITE_B1 = uuid.UUID("bbbbbbbb-0000-0000-0000-000000000001")

AUDITOR = uuid.UUID("cccccccc-0000-0000-0000-0000000000a1")
SUPERVISOR_A1 = uuid.UUID("cccccccc-0000-0000-0000-0000000000a2")
MEMBER = uuid.UUID("cccccccc-0000-0000-0000-0000000000a3")

BASE_TS = datetime(2026, 11, 1, 9, 0, 0, tzinfo=timezone.utc)


def _mk(org, site, actor, action, object_type, object_id, sensitivity, minute):
    return AuditEvent(
        org_id=org,
        site_id=site,
        created_by=actor,
        created_at=BASE_TS + timedelta(minutes=minute),
        updated_at=BASE_TS + timedelta(minutes=minute),
        actor_user_id=actor,
        actor_role="staff",
        action=action,
        object_type=object_type,
        object_id=object_id,
        sensitivity=sensitivity,
        detail={"n": minute},
    )


def seed(session):
    rows = []
    # Org A / site A1: 12 records, actions "member.update" and "login".
    for i in range(12):
        rows.append(
            _mk(ORG_A, SITE_A1, AUDITOR, "member.update" if i % 2 == 0 else "login",
                "member", f"m-a1-{i}", "internal", i)
        )
    # Org A / site A2: 8 records, uniquely identifiable object_type "vip_card".
    for i in range(8):
        rows.append(
            _mk(ORG_A, SITE_A2, SUPERVISOR_A1, "vip_card.issue",
                "vip_card", f"v-a2-{i}", "confidential", 100 + i)
        )
    # Org B / site B1: 5 records.
    for i in range(5):
        rows.append(
            _mk(ORG_B, SITE_B1, MEMBER, "login", "member", f"m-b1-{i}", "internal", 200 + i)
        )
    session.add_all(rows)
    session.commit()


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = TestingSession()
    seed(session)
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session):
    def _override():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def headers(role, user, site=None, org=ORG_A):
    h = {"X-User-Id": str(user), "X-Role": role, "X-Org-Id": str(org)}
    if site is not None:
        h["X-Site-Id"] = str(site)
    return h
