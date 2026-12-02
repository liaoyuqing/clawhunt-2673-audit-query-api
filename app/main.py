from fastapi import FastAPI

from .audit_query import router as audit_router

app = FastAPI(title="Member Space Audit Query API", version="1.0.0")
app.include_router(audit_router)


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}
