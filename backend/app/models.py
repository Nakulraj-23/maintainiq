"""Database tables.

Naming: one class per table. JSON columns hold structured evidence so the UI
and the evidence gate can show exactly what a claim was checked against.
"""
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import get_settings
from app.db import Base

# The 15 MetroPT-3 signals, in dataset order. Analogue ones are used by the
# watcher; digital ones (0/1) are shown on the dashboard and used as context.
ANALOG_SIGNALS = [
    "TP2", "TP3", "H1", "DV_pressure", "Reservoirs", "Oil_temperature", "Motor_current",
]
DIGITAL_SIGNALS = [
    "COMP", "DV_eletric", "Towers", "MPG", "LPS", "Pressure_switch", "Oil_level", "Caudal_impulses",
]
ALL_SIGNALS = ANALOG_SIGNALS + DIGITAL_SIGNALS


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    full_name: Mapped[str] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(32))  # planner | supervisor | admin
    password_hash: Mapped[str] = mapped_column(String(128))


class Asset(Base):
    __tablename__ = "assets"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    kind: Mapped[str] = mapped_column(String(64))
    data_source: Mapped[str] = mapped_column(String(32), default="fixture")  # metropt3 | fixture


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    ts: Mapped[datetime] = mapped_column(DateTime)
    TP2: Mapped[float] = mapped_column(Float)
    TP3: Mapped[float] = mapped_column(Float)
    H1: Mapped[float] = mapped_column(Float)
    DV_pressure: Mapped[float] = mapped_column(Float)
    Reservoirs: Mapped[float] = mapped_column(Float)
    Oil_temperature: Mapped[float] = mapped_column(Float)
    Motor_current: Mapped[float] = mapped_column(Float)
    COMP: Mapped[float] = mapped_column(Float)
    DV_eletric: Mapped[float] = mapped_column(Float)
    Towers: Mapped[float] = mapped_column(Float)
    MPG: Mapped[float] = mapped_column(Float)
    LPS: Mapped[float] = mapped_column(Float)
    Pressure_switch: Mapped[float] = mapped_column(Float)
    Oil_level: Mapped[float] = mapped_column(Float)
    Caudal_impulses: Mapped[float] = mapped_column(Float)

    __table_args__ = (Index("ix_readings_asset_ts", "asset_id", "ts"),)


class ReplayRun(Base):
    """One replay of recorded data through the system, as if it were live."""
    __tablename__ = "replay_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    source: Mapped[str] = mapped_column(String(32))
    start_ts: Mapped[datetime] = mapped_column(DateTime)
    end_ts: Mapped[datetime] = mapped_column(DateTime)
    cursor_ts: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(16), default="running")  # running | done
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class WatcherModel(Base):
    """A trained anomaly model, stored so results are reproducible."""
    __tablename__ = "watcher_models"
    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    trained_from: Mapped[datetime] = mapped_column(DateTime)
    trained_to: Mapped[datetime] = mapped_column(DateTime)
    window_minutes: Mapped[int] = mapped_column(Integer)
    threshold: Mapped[float] = mapped_column(Float)
    state: Mapped[dict] = mapped_column(JSON)  # regimes + per-regime baselines (plain JSON, no pickle)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class WindowScore(Base):
    """Anomaly score of one time window (e.g. 10 minutes) as the watcher saw it."""
    __tablename__ = "window_scores"
    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    model_id: Mapped[int] = mapped_column(ForeignKey("watcher_models.id"))
    window_start: Mapped[datetime] = mapped_column(DateTime)
    score: Mapped[float] = mapped_column(Float)
    flagged: Mapped[bool] = mapped_column(Boolean)
    features: Mapped[dict] = mapped_column(JSON)

    __table_args__ = (Index("ix_scores_asset_window", "asset_id", "window_start", unique=True),)


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    start_ts: Mapped[datetime] = mapped_column(DateTime)
    end_ts: Mapped[datetime] = mapped_column(DateTime)
    peak_score: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(16), default="open")  # open | diagnosed | closed
    # Evidence: the signals that deviated most, with direction and size.
    evidence: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class DocChunk(Base):
    """A passage from the failure-mode library, with its embedding."""
    __tablename__ = "doc_chunks"
    id: Mapped[int] = mapped_column(primary_key=True)
    doc_slug: Mapped[str] = mapped_column(String(64))
    doc_title: Mapped[str] = mapped_column(String(256))
    section: Mapped[str] = mapped_column(String(256))
    text: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text, default="")
    embedder: Mapped[str] = mapped_column(String(32))
    embedding = mapped_column(Vector(get_settings().embed_dim))


class Diagnosis(Base):
    __tablename__ = "diagnoses"
    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("alerts.id"))
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(64))
    retrieved: Mapped[list] = mapped_column(JSON)  # chunk ids + scores shown to the model
    raw: Mapped[dict] = mapped_column(JSON)  # what the model proposed
    gated: Mapped[dict] = mapped_column(JSON)  # what survived the evidence gate, with verdicts
    verdict: Mapped[str] = mapped_column(String(16))  # supported | partial | abstain
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Part(Base):
    __tablename__ = "parts"
    id: Mapped[int] = mapped_column(primary_key=True)
    part_no: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    keywords: Mapped[str] = mapped_column(String(256))
    stock_qty: Mapped[int] = mapped_column(Integer)
    unit_cost_inr: Mapped[float] = mapped_column(Float)
    lead_days: Mapped[int] = mapped_column(Integer)


class DowntimeSlot(Base):
    __tablename__ = "downtime_slots"
    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    start_ts: Mapped[datetime] = mapped_column(DateTime)
    end_ts: Mapped[datetime] = mapped_column(DateTime)
    booked: Mapped[bool] = mapped_column(Boolean, default=False)


class WorkOrder(Base):
    __tablename__ = "work_orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("alerts.id"))
    diagnosis_id: Mapped[int] = mapped_column(ForeignKey("diagnoses.id"))
    status: Mapped[str] = mapped_column(String(24), default="pending_approval")
    title: Mapped[str] = mapped_column(String(256))
    plan: Mapped[dict] = mapped_column(JSON)  # actions, parts, slot, cost, tool calls, gate results
    cost_inr: Mapped[float] = mapped_column(Float, default=0)
    slot_id: Mapped[int | None] = mapped_column(ForeignKey("downtime_slots.id"), nullable=True)
    created_by: Mapped[str] = mapped_column(String(64))
    decided_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decision_note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    diagnosis = relationship("Diagnosis")


class AuditEvent(Base):
    """Append-only log of who did what. Never updated or deleted by the app."""
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    actor: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(64))
    entity: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[int] = mapped_column(Integer)
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class LLMCall(Base):
    """One call to a language model: the trace used for cost and latency reports."""
    __tablename__ = "llm_calls"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    purpose: Mapped[str] = mapped_column(String(32))
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(64))
    prompt_hash: Mapped[str] = mapped_column(String(64))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    cached: Mapped[bool] = mapped_column(Boolean, default=False)
    error: Mapped[str] = mapped_column(Text, default="")


class LLMCache(Base):
    """Recorded model responses, replayed on review day if the network fails."""
    __tablename__ = "llm_cache"
    prompt_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(64))
    response: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
