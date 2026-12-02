# clawhunt-2673-audit-query-api

Audit query API for the member-space platform (Stage ii · audit log module).
Implements `GET /api/audit/events` with time-range / actor / action / object
type / object id / sensitivity filters, keyset cursor pagination (at most 100
rows per page, newest first), role-based data scope, and query self-auditing.

## Stack

- Python 3.11
- FastAPI + Pydantic v2
- SQLAlchemy 2.x (ORM, typed mappings)
- Alembic migrations
- PostgreSQL 16 in production; SQLite is supported for tests

## Layout

```
app/
  config.py        datasource from environment only
  db.py            engine + session
  models.py        AuditEvent (shared field convention, soft delete)
  security.py      identity headers + role gate (S2-IAM integration point)
  audit_scope.py   row-level data scope (org / site)
  cursor.py        opaque keyset cursor (created_at, id)
  audit_query.py   GET /api/audit/events
  main.py          FastAPI app
alembic/           migration env + initial revision
tests/             pytest suites for AC1 / AC2 / AC3 + pagination
scripts/           pg16_smoke.py (live PostgreSQL 16 smoke test)
docs/              API notes and checks evidence
```

## Install

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Configure

All configuration is read from environment variables (no secrets in the repo):

- `AUDIT_DATABASE_URL` — SQLAlchemy URL. Default `sqlite:///./audit_dev.db`.
  For PostgreSQL 16 use e.g. `postgresql+psycopg://user:<password>@host:5432/dbname`.

## Migrate

```
set AUDIT_DATABASE_URL=<sqlalchemy-url>
alembic upgrade head
```

## Run

```
set AUDIT_DATABASE_URL=<sqlalchemy-url>
uvicorn app.main:app --port 8000
```

## Test

```
python -m pytest
```

Expected: `17 passed`, exit code 0. The suites use an in-memory SQLite database
and FastAPI's TestClient; no external service is required.

Live PostgreSQL 16 check (optional, requires a reachable PG16 and prior
`alembic upgrade head`):

```
set PG16_URL=<sqlalchemy-url>
python scripts/pg16_smoke.py
```

## Identity and roles (S2-IAM integration point)

`security.py` consumes identity injected by a trusted gateway via headers
`X-User-Id`, `X-Role`, `X-Org-Id`, `X-Site-Id`. In production the gateway
validates the S2-IAM token and strips caller-supplied copies. For this work
order S2-IAM is a mock: the headers are trusted as-is and only their format is
validated. Replace `get_principal` with real S2-IAM token verification when
that dependency lands.

Role matrix:

| Role            | Scope                    |
| --------------- | ------------------------ |
| auditor         | whole organization       |
| system_admin    | whole organization       |
| ops_supervisor  | own site only            |
| any other role  | 403 Forbidden            |

## Endpoint

`GET /api/audit/events`

Query parameters: `created_from`, `created_to` (ISO 8601), `actor_user_id`,
`action`, `object_type`, `object_id`, `sensitivity`, `limit` (1..100; values above 100 are rejected with HTTP 422),
`cursor` (opaque token from a previous page's `page.next_cursor`).

Response:

```json
{
  "items": [ /* audit events, newest first */ ],
  "page": { "limit": 50, "returned": 50, "has_more": true, "next_cursor": "..." }
}
```

Every successful query appends one record with `action = "audit.query"`.

## Notes / gaps

- Keyset pagination uses `(created_at, id)` so pages are stable under inserts.
- `site_id` is mandatory in the shared schema; org-wide readers store the
  zero-UUID as "all sites" on their own `audit.query` rows.
- Deleted records are excluded (`deleted_at IS NULL`).