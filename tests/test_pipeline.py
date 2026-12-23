from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from radar.api import app
from radar.cli import main, record
from radar.db import Asset, Quote, engine
from radar.ingest import ingest, parse
from radar.model import FEATURES, build_features, fit_score, labeled
from radar.simulator import SessionBar, simulate

FIXTURE = Path(__file__).parent / "fixtures" / "three_sessions.csv"
PARAMS = {"seed": 417, "threshold": 0.5, "fee_bps": 12.0, "slip_bps": 8.0, "capital": 10000.0}


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.sqlite'}")
    command.upgrade(Config("alembic.ini"), "head")


def test_import_idempotent_and_invalid(database):
    raw = FIXTURE.read_bytes()
    with Session(engine()) as session, session.begin():
        first = ingest(session, raw, "ABC", "local", {})
        assert ingest(session, raw, "ABC", "local", {}) == first
        assert session.scalar(select(func.count()).select_from(Quote)) == 3
    for invalid in (
        raw + raw.splitlines(keepends=True)[1],
        raw.replace(b"2025-01-03", b"2025-01-04"),
        raw.replace(b",112,", b",NaN,"),
        raw.replace(b",112,", b",80,"),
    ):
        with pytest.raises(ValueError, match="Linha"):
            parse(invalid)


def test_purging_and_causal_prediction():
    rng = np.random.default_rng(10)
    frame = pd.DataFrame(
        {
            "date": pd.bdate_range("2020-01-01", periods=500).date,
            "close": 100 * np.cumprod(1 + rng.normal(0, 0.02, 500)),
            "volume": rng.integers(1000, 8000, 500),
        }
    )
    boundary = frame["date"].iloc[350]
    data = labeled(frame)
    training = data[data["through"] < boundary]
    assert training.index[-1] == 344
    assert training["through"].max() < boundary
    modified = frame.copy()
    modified.loc[381:, ["close", "volume"]] *= 50
    pd.testing.assert_frame_equal(
        build_features(frame).iloc[:381], build_features(modified).iloc[:381]
    )
    eval_a = data.loc[350:380]
    eval_b = labeled(modified).loc[350:380]
    model, probabilities, _ = fit_score(training, eval_a, 417)
    np.testing.assert_array_equal(probabilities, model.predict_proba(eval_b[FEATURES])[:, 1])


def test_simulator_matches_manual_ledger():
    bars = [
        SessionBar(row["day"], row["open"], row["close"]) for row in parse(FIXTURE.read_bytes())
    ]
    result = simulate(bars, {bars[0].day: True, bars[1].day: False}, 100, 100, 1000)
    units = 1000 / (110 * 1.01 * 1.01)
    final = units * 120 * 0.99 * 0.99
    assert result["trades"][0]["date"] == "2025-01-03"
    assert result["trades"][0]["price"] == pytest.approx(111.10)
    assert result["trades"][0]["cash"] == 0
    assert result["trades"][0]["units"] == pytest.approx(units)
    assert result["balance"] == pytest.approx(final)
    assert result["drawdown"] == pytest.approx(units * 97 / 1000 - 1)
    assert result["exposure"] == pytest.approx(1 / 3)
    assert result["cost"] == pytest.approx(units * (1.10 + 1.111 + 1.20 + 1.188))


def test_costs_can_erase_edge():
    bars = [
        SessionBar(date(2025, 1, 2), 100, 100),
        SessionBar(date(2025, 1, 3), 101, 101),
        SessionBar(date(2025, 1, 6), 100, 100),
        SessionBar(date(2025, 1, 7), 100, 100.5),
    ]
    signals = {bars[0].day: False, bars[1].day: True}

    def delta(fee):
        return (
            simulate(bars, signals, fee, 0, 1000, initial_position=True)["return"]
            - simulate(bars, {}, fee, 0, 1000, buy_hold=True)["return"]
        )

    assert delta(0) > 0 > delta(100)


def test_import_train_serve_and_isolate(database, monkeypatch):
    monkeypatch.setattr("sys.argv", ["radar", "demo"])
    monkeypatch.delenv("RADAR_LOCAL", raising=False)
    main()
    client = TestClient(app)
    assets = client.get("/api/assets").json()
    assert len(assets) == 3
    assert all(asset["mode"] == "demo" for asset in assets)
    asset_id = assets[0]["id"]
    assert len(client.get(f"/api/assets/{asset_id}/quotes").json()) > 500
    experiment = client.get(f"/api/assets/{asset_id}/experiments").json()[0]
    result = experiment["result"]
    assert result["status"] == "ok"
    assert result["model"]["test"]["n"] > 60
    assert result["gross_delta"] > 0 > result["net_delta"]
    assert result["from"] > result["model"]["test_from"]
    for side in ("strategy", "reference"):
        equity = result[side]["equity"]
        assert (equity[0]["date"], equity[-1]["date"]) == (result["from"], result["to"])
        assert result[side]["trades"][-1]["date"] <= result["to"]
    with Session(engine()) as session, session.begin():
        local = ingest(session, FIXTURE.read_bytes(), "ABC", "local", {})
        assert record(session, local, PARAMS)["status"] == "insufficient"
        assert session.get(Asset, local) is not None
    assert client.get("/api/assets?mode=local").status_code == 404
    assert client.get(f"/api/assets/{local}/quotes").status_code == 404
    monkeypatch.setenv("RADAR_LOCAL", "1")
    assert client.get("/api/assets?mode=local").json()[0]["id"] == local
    assert (
        client.get(f"/api/assets/{local}/experiments?mode=local").json()[0]["result"]["status"]
        == "insufficient"
    )
