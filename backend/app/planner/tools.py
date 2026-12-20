"""Tools the planner may call. They are ordinary functions over our database.

The model never touches the database directly: it can only ask for one of
these tools by name with arguments, and the code checks the arguments before
running anything. Every tool is read-only; nothing is booked or ordered until
a supervisor approves the work order.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DowntimeSlot, Part

# Assumed internal labour rate, INR per technician-hour. A placeholder that a
# plant would set; shown in the UI as an assumption, not a market figure.
LABOUR_RATE_INR = 650.0

SPEC = [
    {"name": "check_parts_stock",
     "description": "Stock, unit cost (INR) and lead time for parts.",
     "args": {"part_nos": "list of part numbers"}},
    {"name": "find_downtime_slot",
     "description": "Earliest free maintenance window of at least `hours` hours after `after`.",
     "args": {"hours": "number", "after": "ISO date-time, optional"}},
    {"name": "estimate_cost",
     "description": "Total cost of parts plus labour.",
     "args": {"parts": "list of {part_no, qty}", "labour_hours": "number"}},
]


class ToolError(ValueError):
    pass


def check_parts_stock(db: Session, part_nos: list[str]) -> dict:
    if not isinstance(part_nos, list) or not part_nos or len(part_nos) > 10:
        raise ToolError("part_nos must be a list of 1-10 part numbers")
    found = {p.part_no: p for p in db.scalars(select(Part).where(Part.part_no.in_([str(x) for x in part_nos])))}
    return {"parts": [
        {"part_no": n, "found": n in found, "name": found[n].name if n in found else None,
         "stock_qty": found[n].stock_qty if n in found else 0,
         "unit_cost_inr": found[n].unit_cost_inr if n in found else None,
         "lead_days": found[n].lead_days if n in found else None}
        for n in part_nos
    ]}


def find_downtime_slot(db: Session, asset_id: int, hours: float, after: str | None = None,
                       now: datetime | None = None) -> dict:
    try:
        hours = float(hours)
    except (TypeError, ValueError) as exc:
        raise ToolError("hours must be a number") from exc
    if not 0 < hours <= 24:
        raise ToolError("hours must be between 0 and 24")
    start = now or datetime.now()
    if after:
        try:
            start = max(start, datetime.fromisoformat(str(after)))
        except ValueError as exc:
            raise ToolError("after must be an ISO date-time") from exc
    slots = db.scalars(
        select(DowntimeSlot).where(DowntimeSlot.asset_id == asset_id, DowntimeSlot.booked.is_(False),
                                   DowntimeSlot.start_ts >= start).order_by(DowntimeSlot.start_ts)
    ).all()
    for s in slots:
        if (s.end_ts - s.start_ts) >= timedelta(hours=hours):
            return {"slot_id": s.id, "start": s.start_ts.isoformat(), "end": s.end_ts.isoformat(),
                    "hours": round((s.end_ts - s.start_ts).total_seconds() / 3600, 1)}
    return {"slot_id": None, "message": "No free window long enough was found."}


def estimate_cost(db: Session, parts: list[dict], labour_hours: float) -> dict:
    if not isinstance(parts, list):
        raise ToolError("parts must be a list")
    lines, total = [], 0.0
    for item in parts:
        n, q = str(item.get("part_no")), int(item.get("qty", 1))
        if not 1 <= q <= 20:
            raise ToolError("qty must be 1-20")
        p = db.scalar(select(Part).where(Part.part_no == n))
        if p is None:
            raise ToolError(f"unknown part {n}")
        cost = round(p.unit_cost_inr * q, 2)
        lines.append({"part_no": n, "qty": q, "cost_inr": cost})
        total += cost
    labour = round(float(labour_hours) * LABOUR_RATE_INR, 2)
    return {"lines": lines, "parts_inr": round(total, 2), "labour_hours": float(labour_hours),
            "labour_rate_inr": LABOUR_RATE_INR, "labour_inr": labour, "total_inr": round(total + labour, 2)}


def run_tool(db: Session, name: str, args: dict, asset_id: int, now: datetime) -> dict:
    if not isinstance(args, dict):
        raise ToolError("args must be an object")
    if name == "check_parts_stock":
        return check_parts_stock(db, args.get("part_nos"))
    if name == "find_downtime_slot":
        return find_downtime_slot(db, asset_id, args.get("hours"), args.get("after"), now=now)
    if name == "estimate_cost":
        return estimate_cost(db, args.get("parts") or [], args.get("labour_hours") or 0)
    raise ToolError(f"unknown tool {name}")
