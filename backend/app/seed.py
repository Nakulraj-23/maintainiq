"""Demo reference data: users, a parts catalogue and depot downtime windows.

All of this is SYNTHETIC and labelled as such in the UI. Part prices are
rough placeholders for a demo, not quotes. Passwords come from the
environment (SEED_PASSWORD), with a development default printed on setup.
"""
from __future__ import annotations

import os
from datetime import datetime, time, timedelta

import bcrypt
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import DowntimeSlot, Part, User

USERS = [
    ("planner", "Maintenance Planner (demo)", "planner"),
    ("supervisor", "Shift Supervisor (demo)", "supervisor"),
    ("admin", "Administrator (demo)", "admin"),
]

# part_no, name, keywords, stock, unit cost (INR, placeholder), lead days
PARTS = [
    ("hose-coupling", "Pneumatic hose with couplings", "hose coupling leak", 6, 1850, 2),
    ("pipe-seal-kit", "Pipe joint seal kit", "seal joint leak", 10, 950, 1),
    ("solenoid-valve", "Drain solenoid valve", "solenoid drain valve", 2, 4200, 5),
    ("oil-filter", "Compressor oil filter", "oil filter", 8, 1200, 2),
    ("compressor-oil-5l", "Compressor oil, 5 litres", "oil", 12, 2600, 1),
    ("oil-cooler-clean-kit", "Oil cooler cleaning kit", "cooler clean", 3, 1500, 3),
    ("dryer-desiccant-kit", "Air dryer desiccant kit", "dryer desiccant", 2, 5400, 7),
    ("dryer-solenoid-valve", "Dryer tower solenoid valve", "dryer solenoid tower", 1, 3900, 6),
    ("intake-valve-kit", "Intake (unloader) valve overhaul kit", "intake unloader valve", 1, 6800, 10),
    ("intake-filter", "Air intake filter", "intake filter", 5, 900, 2),
    ("pressure-switch", "Pressure switch", "pressure switch governor", 2, 3100, 4),
    ("motor-bearing-kit", "Motor bearing kit", "bearing motor", 1, 7400, 12),
    ("contactor", "Motor contactor", "contactor motor", 2, 2300, 4),
    ("separator-element", "Oil separator element", "separator", 3, 4600, 6),
    ("check-valve", "Non-return (check) valve", "check valve non-return", 0, 2800, 8),
    ("pressure-sensor", "Pressure transducer", "sensor pressure", 2, 5200, 9),
    ("temperature-sensor", "Temperature sensor", "sensor temperature", 3, 1900, 5),
]


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=12)).decode()


def seed_users(db: Session) -> str:
    pw = os.environ.get("SEED_PASSWORD", "maintainiq-demo")
    for username, name, role in USERS:
        u = db.scalar(select(User).where(User.username == username))
        if u is None:
            db.add(User(username=username, full_name=name, role=role, password_hash=hash_password(pw)))
    db.commit()
    return pw


def seed_parts(db: Session) -> int:
    db.execute(delete(Part))
    for no, name, kw, stock, cost, lead in PARTS:
        db.add(Part(part_no=no, name=name, keywords=kw, stock_qty=stock, unit_cost_inr=cost, lead_days=lead))
    db.commit()
    return len(PARTS)


def seed_slots(db: Session, asset_id: int, start: datetime, end: datetime) -> int:
    """Night windows 00:30-05:00 every day, plus a long Sunday window 08:00-20:00."""
    db.execute(delete(DowntimeSlot).where(DowntimeSlot.asset_id == asset_id))
    n, day = 0, start.date()
    while day <= end.date() + timedelta(days=14):
        db.add(DowntimeSlot(asset_id=asset_id, start_ts=datetime.combine(day, time(0, 30)),
                            end_ts=datetime.combine(day, time(5, 0))))
        n += 1
        if day.weekday() == 6:
            db.add(DowntimeSlot(asset_id=asset_id, start_ts=datetime.combine(day, time(8, 0)),
                                end_ts=datetime.combine(day, time(20, 0))))
            n += 1
        day += timedelta(days=1)
    db.commit()
    return n
