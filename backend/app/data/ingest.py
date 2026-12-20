"""Load a recording into PostgreSQL with COPY (fast: ~1.5M rows in under a minute).

The whole recording is stored once. "Replay" then moves a cursor through it,
so the system only ever sees readings up to the current demo time.
"""
from __future__ import annotations

import io

import pandas as pd
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.data.metropt import Dataset
from app.models import ALL_SIGNALS, Asset, SensorReading

ASSET_CODE = "APU-01"
ASSET_NAME = {
    "metropt3": "Metro train air production unit (MetroPT-3, real data)",
    "fixture": "Air production unit (SYNTHETIC test data)",
}


def get_or_create_asset(db: Session, source: str) -> Asset:
    asset = db.scalar(select(Asset).where(Asset.code == ASSET_CODE))
    if asset is None:
        asset = Asset(code=ASSET_CODE, name=ASSET_NAME[source], kind="Air compressor", data_source=source)
        db.add(asset)
        db.flush()
    else:
        asset.name, asset.data_source = ASSET_NAME[source], source
    return asset


def ingest(db: Session, ds: Dataset, chunk_rows: int = 200_000) -> int:
    """Replace the asset's readings with the dataset. Returns rows written."""
    asset = get_or_create_asset(db, ds.source)
    db.execute(delete(SensorReading).where(SensorReading.asset_id == asset.id))
    db.commit()

    cols = ["asset_id", "ts", *ALL_SIGNALS]
    quoted = ", ".join('"' + c + '"' for c in cols)  # signal names are case-sensitive
    copy_sql = f"COPY sensor_readings ({quoted}) FROM STDIN WITH (FORMAT csv)"
    frame = ds.frame
    raw = db.connection().connection  # the underlying psycopg connection
    written = 0
    with raw.cursor() as cur:
        for start in range(0, len(frame), chunk_rows):
            part = frame.iloc[start:start + chunk_rows]
            out = pd.DataFrame({"asset_id": asset.id, "ts": part.index.strftime("%Y-%m-%d %H:%M:%S")})
            for s in ALL_SIGNALS:
                out[s] = part[s].to_numpy()
            buf = io.StringIO()
            out.to_csv(buf, index=False, header=False, float_format="%.4f")
            with cur.copy(copy_sql) as cp:
                cp.write(buf.getvalue())
            written += len(part)
    db.commit()
    return written


def readings_frame(db: Session, asset_id: int, start, end) -> pd.DataFrame:
    """Readings in [start, end) as a time-indexed frame with the MetroPT-3 columns."""
    rows = db.execute(
        select(SensorReading.ts, *[getattr(SensorReading, s) for s in ALL_SIGNALS])
        .where(SensorReading.asset_id == asset_id, SensorReading.ts >= start, SensorReading.ts < end)
        .order_by(SensorReading.ts)
    ).all()
    df = pd.DataFrame(rows, columns=["ts", *ALL_SIGNALS])
    if df.empty:
        return pd.DataFrame(columns=ALL_SIGNALS, index=pd.DatetimeIndex([], name="ts"))
    return df.set_index(pd.DatetimeIndex(df.pop("ts"), name="ts")).astype("float32")
