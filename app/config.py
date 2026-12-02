import os

# Datasource is configured only through environment variables.
# Production target is PostgreSQL 16; tests may use SQLite.
DATABASE_URL = os.getenv(
    "AUDIT_DATABASE_URL",
    "sqlite:///./audit_dev.db",
)

# Default page size and hard cap for the audit query endpoint.
DEFAULT_PAGE_SIZE = int(os.getenv("AUDIT_DEFAULT_PAGE_SIZE", "50"))
MAX_PAGE_SIZE = 100
