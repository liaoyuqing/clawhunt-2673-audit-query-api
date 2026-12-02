"""Produce docs/checks/pg16-smoke.log: reset schema, run alembic, run smoke.

Datasource comes only from the PG16_URL environment variable (SQLAlchemy
URL). No credentials are stored in this file or anywhere in the repo.
"""
import os
import subprocess
import sys

from sqlalchemy import create_engine, text

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(HERE, "docs", "checks", "pg16-smoke.log")

URL = os.environ.get("PG16_URL")
if not URL:
    print("PG16_URL not set")
    sys.exit(2)


def _child_env():
    e = dict(os.environ)
    e["AUDIT_DATABASE_URL"] = URL
    e["PYTHONIOENCODING"] = "utf-8"
    e["PYTHONUTF8"] = "1"
    return e


def run(cmd):
    p = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True,
                       env=_child_env(), encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    return out.strip(), p.returncode


def reset_schema():
    eng = create_engine(URL, future=True)
    with eng.begin() as conn:
        conn.execute(text("drop table if exists audit_events"))
        conn.execute(text("delete from alembic_version"))
    eng.dispose()
    return "reset ok", 0


def main():
    lines = []
    lines.append("== reset dazi_test16 audit schema (SQLAlchemy) ==")
    try:
        out, rc = reset_schema()
    except Exception as exc:  # noqa: BLE001
        out, rc = "reset error: %s" % exc, 1
    lines.append(out)
    lines.append("RESET_EXIT=%d" % rc)

    lines.append("== python -m alembic upgrade head ==")
    out, rc = run([sys.executable, "-m", "alembic", "upgrade", "head"])
    lines.append(out)
    lines.append("ALEMBIC_EXIT=%d" % rc)
    if rc != 0:
        _write(lines)
        sys.exit(rc)

    lines.append("== python scripts/pg16_smoke.py ==")
    out, rc = run([sys.executable, os.path.join("scripts", "pg16_smoke.py")])
    lines.append(out)
    lines.append("SMOKE_EXIT=%d" % rc)
    _write(lines)
    sys.exit(rc)


def _write(lines):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
