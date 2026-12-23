import os
from datetime import date
from functools import lru_cache

from sqlalchemy import JSON, Date, Float, ForeignKey, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def database_url() -> str:
    return os.getenv("DATABASE_URL", "sqlite:///radar.sqlite")


def engine():
    return engine_for(database_url())


@lru_cache(maxsize=4)
def engine_for(url: str):
    return create_engine(url)


class Base(DeclarativeBase):
    pass


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32))
    mode: Mapped[str] = mapped_column(String(10), index=True)
    provenance: Mapped[dict] = mapped_column(JSON)


class Quote(Base):
    __tablename__ = "quotes"

    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[float] = mapped_column(Float)


class Experiment(Base):
    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), index=True)
    created_at: Mapped[str] = mapped_column(String(40))
    parameters: Mapped[dict] = mapped_column(JSON)


class Result(Base):
    __tablename__ = "results"

    experiment_id: Mapped[str] = mapped_column(ForeignKey("experiments.id"), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON)
