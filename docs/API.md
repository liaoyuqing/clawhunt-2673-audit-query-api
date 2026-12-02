# API: GET /api/audit/events

Audit query endpoint. Returns audit events newest-first with cursor pagination,
scoped by the caller's role, and writes one `audit.query` record per call.

## Request headers (identity, injected by gateway)

| Header      | Required | Meaning                          |
| ----------- | -------- | -------------------------------- |
| X-User-Id   | yes      | caller user UUID                 |
| X-Role      | yes      | role name                        |
| X-Org-Id    | yes      | caller organization UUID         |
| X-Site-Id   | cond.    | required for site-scoped roles   |

## Query parameters

| Name          | Type            | Notes                                   |
| ------------- | --------------- | --------------------------------------- |
| created_from  | ISO 8601        | inclusive lower bound on created_at     |
| created_to    | ISO 8601        | inclusive upper bound on created_at     |
| actor_user_id | UUID            | exact match                             |
| action        | string          | exact match (e.g. `login`)            |
| object_type   | string          | exact match                             |
| object_id     | string          | exact match                             |
| sensitivity   | string          | exact match                             |
| limit         | int 1..100      | page size, capped at 100                |
| cursor        | opaque string   | `page.next_cursor` from previous page |

## Responses

- 200: JSON `{ items: [...], page: { limit, returned, has_more, next_cursor } }`
- 400: invalid cursor
- 401: missing / malformed identity header
- 403: role not authorized (or site-scoped role without site)

## Data scope

- auditor / system_admin: all events in the caller's org.
- ops_supervisor: events in the caller's org AND own site only.

## Auditing

Each successful call inserts one `audit_events` row with `action = "audit.query"`
and `detail = { filters, returned }`. A 403 request writes nothing.
