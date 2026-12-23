export type Mode = "demo" | "local";
export type Asset = {
  id: string;
  symbol: string;
  mode: Mode;
  provenance: {
    source: string;
    source_date: string;
    imported_at: string;
    format: string;
    price_basis: string;
    terms: string;
    redistribution: string;
    sha256: string;
  };
};
export type Quote = {
  day: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
};
export type Trade = {
  date: string;
  side: string;
  timing: string;
  price: number;
  units: number;
  cash: number;
  cost: number;
};
export type Point = { date: string; value: number };
export type Portfolio = {
  balance: number;
  return: number;
  drawdown: number;
  cost: number;
  exposure: number;
  trades: Trade[];
  equity: Point[];
};
export type Metrics = {
  n: number;
  brier: number;
  naive_brier: number;
  auc: number | null;
  calibration: { n: number; predicted: number; observed: number }[];
};
export type Period = Metrics & { from: string; to: string; train_n?: number };
export type Model = {
  horizon: number;
  train_n: number;
  folds: Period[];
  periods: Period[];
  test: Metrics;
  test_from: string;
  test_to: string;
  forecast: number | null;
  forecast_date: string;
  features: string[];
  naive: number;
};
export type Success = {
  status: "ok";
  model: Model;
  strategy: Portfolio;
  reference: Portfolio;
  net_delta: number;
  gross_delta: number;
  from: string;
  to: string;
};
export type Experiment = {
  id: string;
  created_at: string;
  parameters: {
    threshold: number;
    capital: number;
    fee_bps: number;
    slip_bps: number;
    revision: string;
  };
  result: Success | { status: "insufficient"; reason: string };
};
