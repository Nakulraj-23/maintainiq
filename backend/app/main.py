"""FastAPI application entry point: `uvicorn app.main:app`."""
from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, routes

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


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}
