"""Perspecta API — Step 2 minimal app.

Step 3 extends this file with POST /api/audits, GET /api/audits/{id} and CORS.
For now it proves the api container boots and answers health checks.
"""

from fastapi import FastAPI

app = FastAPI(title="Perspecta API", version="0.1.0")


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "perspecta-api"}


@app.get("/")
def root() -> dict[str, str]:
    return {"service": "perspecta-api", "docs": "/docs"}
