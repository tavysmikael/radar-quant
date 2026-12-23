import csv
import io
import json
import math
import re
from datetime import date, datetime, timezone
from hashlib import sha256

import exchange_calendars as xcals
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from radar.db import Asset, Quote

COLUMNS = ("date", "open", "high", "low", "close", "volume")


def calendar():
    return xcals.get_calendar("BVMF", start="1995-01-01", end="2050-12-31")


def parse(raw: bytes) -> list[dict]:
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if tuple(reader.fieldnames or ()) != COLUMNS:
        raise ValueError(f"Cabeçalho esperado: {','.join(COLUMNS)}")
    rows: dict[date, dict] = {}
    sessions = calendar()
    for line, row in enumerate(reader, 2):
        try:
            day = date.fromisoformat(row["date"])
            if (
                row["date"] != day.isoformat()
                or day > date.today()
                or not sessions.is_session(day.isoformat())
            ):
                raise ValueError("data não corresponde a pregão histórico da B3")
            if day in rows or None in row:
                raise ValueError("data duplicada ou coluna extra")
            values = {name: float(row[name]) for name in COLUMNS[1:]}
            if not all(math.isfinite(value) for value in values.values()):
                raise ValueError("valor não finito")
            o, h, low, c, v = (values[name] for name in COLUMNS[1:])
            if not (0 < low <= min(o, c) <= max(o, c) <= h and v >= 0):
                raise ValueError("OHLCV inconsistente")
            rows[day] = {"day": day, **values}
        except (ValueError, TypeError) as error:
            raise ValueError(f"Linha {line}: {error}") from error
    if not rows:
        raise ValueError("Arquivo sem cotações.")
    return [rows[day] for day in sorted(rows)]


def ingest(session: Session, raw: bytes, symbol: str, mode: str, provenance: dict) -> str:
    if not re.fullmatch(r"[A-Z0-9-]{1,32}", symbol) or mode not in {"demo", "local"}:
        raise ValueError("Identificador ou ambiente inválido.")
    rows = parse(raw)
    fingerprint = sha256(raw).hexdigest()
    source = {**provenance, "format": "CSV UTF-8 OHLCV diário", "sha256": fingerprint}
    identity = sha256(json.dumps(source, sort_keys=True).encode()).hexdigest()
    asset_id = f"{mode}:{symbol}:{identity}"
    insert = pg_insert if session.get_bind().dialect.name == "postgresql" else sqlite_insert
    values = {**source, "imported_at": datetime.now(timezone.utc).isoformat()}
    session.execute(
        insert(Asset)
        .values(
            id=asset_id,
            symbol=symbol,
            mode=mode,
            provenance=values,
        )
        .on_conflict_do_nothing()
    )
    for start in range(0, len(rows), 100):
        session.execute(
            insert(Quote)
            .values([{"asset_id": asset_id, **row} for row in rows[start : start + 100]])
            .on_conflict_do_nothing()
        )
    return asset_id
