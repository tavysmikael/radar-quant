import os
from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.contracts import Evaluated, InsufficientResult
from radar.db import Asset, Experiment, Quote, Result, engine

Mode = Literal["demo", "local"]
app = FastAPI(
    title="Radar Quant",
    version="0.1.0",
    openapi_url="/api/openapi.json",
    docs_url="/api/docs",
    redoc_url=None,
)


class QuoteView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    day: date
    open: float
    high: float
    low: float
    close: float
    volume: float


class AssetView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    symbol: str
    mode: Mode
    provenance: dict


class ExperimentView(BaseModel):
    id: str
    created_at: str
    parameters: dict
    result: Evaluated | InsufficientResult


def check_mode(mode: Mode) -> None:
    if mode == "local" and os.getenv("RADAR_LOCAL") != "1":
        raise HTTPException(404, "Pesquisa local desativada neste servidor.")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/assets")
def assets(mode: Mode = "demo") -> list[AssetView]:
    check_mode(mode)
    with Session(engine()) as session:
        rows = session.scalars(select(Asset).where(Asset.mode == mode).order_by(Asset.symbol)).all()
        return [AssetView.model_validate(row) for row in rows]


@app.get("/api/assets/{asset_id}/quotes")
def quotes(asset_id: str, mode: Mode = "demo") -> list[QuoteView]:
    check_mode(mode)
    with Session(engine()) as session:
        asset = session.get(Asset, asset_id)
        if asset is None or asset.mode != mode:
            raise HTTPException(404, "Série não encontrada.")
        rows = session.scalars(
            select(Quote)
            .where(
                Quote.asset_id == asset_id,
            )
            .order_by(Quote.day)
        ).all()
        return [QuoteView.model_validate(row) for row in rows]


@app.get("/api/assets/{asset_id}/experiments")
def experiments(asset_id: str, mode: Mode = "demo") -> list[ExperimentView]:
    check_mode(mode)
    with Session(engine()) as session:
        asset = session.get(Asset, asset_id)
        if asset is None or asset.mode != mode:
            raise HTTPException(404, "Série não encontrada.")
        rows = session.execute(
            select(Experiment, Result)
            .join(
                Result,
                Result.experiment_id == Experiment.id,
            )
            .where(Experiment.asset_id == asset_id)
            .order_by(Experiment.created_at.desc())
        ).all()
        return [
            ExperimentView(
                id=exp.id,
                created_at=exp.created_at,
                parameters=exp.parameters,
                result=Evaluated.model_validate(result.payload)
                if result.payload["status"] == "ok"
                else InsufficientResult.model_validate(result.payload),
            )
            for exp, result in rows
        ]
