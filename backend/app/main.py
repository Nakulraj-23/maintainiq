"""FastAPI application entry point: `uvicorn app.main:app`."""
from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import auth, routes, routes_v2
from app.config import REPO_DIR

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="MaintainIQ", version="0.1.0",
              description="Evidence-gated AI maintenance crew for an air compressor (research prototype).")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"], allow_headers=["*"],
)
app.include_router(auth.router)
app.include_router(routes.router)
app.include_router(routes_v2.router)


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


# Demo mode: after `npm run build`, the API also serves the dashboard, so the
# whole app runs as ONE process on http://localhost:8000.
DIST = REPO_DIR / "frontend" / "dist"
if (DIST / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path.startswith("api"):
            raise HTTPException(404, "Not found")
        f = (DIST / path).resolve()
        if path and f.is_file() and DIST.resolve() in f.parents:  # never serve files outside dist/
            return FileResponse(f)
        return FileResponse(DIST / "index.html")
