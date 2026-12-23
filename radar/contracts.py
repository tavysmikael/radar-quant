from typing import Literal

from pydantic import BaseModel, Field


class Calibration(BaseModel):
    n: int
    predicted: float
    observed: float


class Metrics(BaseModel):
    n: int
    brier: float
    naive_brier: float
    auc: float | None
    calibration: list[Calibration]


class Period(Metrics):
    start: str = Field(alias="from")
    end: str = Field(alias="to")
    train_n: int | None = None


class ModelResult(BaseModel):
    horizon: int
    train_n: int
    folds: list[Period]
    periods: list[Period]
    test: Metrics
    test_from: str
    test_to: str
    forecast: float | None
    forecast_date: str
    features: list[str]
    naive: float


class EquityPoint(BaseModel):
    date: str
    value: float


class Trade(BaseModel):
    date: str
    side: Literal["entrada", "saída"]
    timing: str
    price: float
    units: float
    cost: float
    cash: float


class Portfolio(BaseModel):
    balance: float
    cumulative_return: float = Field(alias="return")
    drawdown: float
    cost: float
    exposure: float
    trades: list[Trade]
    equity: list[EquityPoint]


class Evaluated(BaseModel):
    status: Literal["ok"]
    model: ModelResult
    strategy: Portfolio
    reference: Portfolio
    gross_delta: float
    net_delta: float
    start: str = Field(alias="from")
    end: str = Field(alias="to")


class InsufficientResult(BaseModel):
    status: Literal["insufficient"]
    reason: str
