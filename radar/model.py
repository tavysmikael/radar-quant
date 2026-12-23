import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HORIZON = 5
FEATURES = ["ret1", "ret5", "ret20", "vol20", "relative_volume"]


class Insufficient(ValueError):
    pass


def build_features(frame: pd.DataFrame) -> pd.DataFrame:
    close, volume = frame["close"], frame["volume"]
    daily = close.pct_change()
    return pd.DataFrame(
        {
            "ret1": daily,
            "ret5": close.pct_change(5),
            "ret20": close.pct_change(20),
            "vol20": daily.rolling(20).std(),
            "relative_volume": volume / volume.rolling(20).mean().replace(0, np.nan),
        }
    )


def labeled(frame: pd.DataFrame) -> pd.DataFrame:
    ahead = frame["close"].shift(-HORIZON)
    labels = (ahead > frame["close"]).where(ahead.notna())
    return (
        build_features(frame)
        .assign(
            target=labels,
            through=frame["date"].shift(-HORIZON),
            date=frame["date"],
        )
        .dropna()
    )


def metrics(y, probability, naive: float) -> dict:
    bins = []
    for low in np.arange(5) / 5:
        mask = (probability >= low) & (
            (probability <= 1) if low == 0.8 else (probability < low + 0.2)
        )
        if mask.any():
            bins.append(
                {
                    "n": int(mask.sum()),
                    "predicted": float(probability[mask].mean()),
                    "observed": float(y[mask].mean()),
                }
            )
    return {
        "n": len(y),
        "brier": float(brier_score_loss(y, probability)),
        "naive_brier": float(brier_score_loss(y, np.full(len(y), naive))),
        "auc": float(roc_auc_score(y, probability)) if y.nunique() == 2 else None,
        "calibration": bins,
    }


def fit_score(train: pd.DataFrame, evaluation: pd.DataFrame, seed: int):
    if len(train) < 120 or train["target"].nunique() != 2 or len(evaluation) < 15:
        raise Insufficient("Histórico válido ou diversidade de classes insuficiente.")
    y = train["target"].astype(int)
    model = make_pipeline(StandardScaler(), LogisticRegression(random_state=seed))
    model.fit(train[FEATURES], y)
    return model, model.predict_proba(evaluation[FEATURES])[:, 1], float(y.mean())


def evaluate(frame: pd.DataFrame, seed: int) -> tuple[dict, dict]:
    if len(frame) < 500:
        raise Insufficient("São necessários pelo menos 500 pregões completos.")
    labeled_rows = labeled(frame)
    test_start = frame["date"].iloc[int(len(frame) * 0.75)]
    development = labeled_rows[labeled_rows["through"] < test_start]
    test = labeled_rows[labeled_rows["date"] >= test_start]
    if len(development) < 240 or len(test) < 60:
        raise Insufficient("Dados utilizáveis insuficientes para a validação temporal.")
    folds = []
    for train_idx, val_idx in TimeSeriesSplit(n_splits=3, test_size=len(development) // 6).split(
        development
    ):
        val = development.iloc[val_idx]
        train = development.iloc[train_idx]
        train = train[train["through"] < val["date"].iloc[0]]
        next_index = val_idx[-1] + 1
        if next_index < len(development):
            val = val[val["through"] < development["date"].iloc[next_index]]
        _, p, naive = fit_score(train, val, seed)
        folds.append(
            {
                "from": val["date"].iloc[0].isoformat(),
                "to": val["date"].iloc[-1].isoformat(),
                "train_n": len(train),
                **metrics(val["target"].astype(int), p, naive),
            }
        )
    model, p, naive = fit_score(development, test, seed)
    periods = []
    for indices in np.array_split(np.arange(len(test)), 3):
        part = test.iloc[indices]
        periods.append(
            {
                "from": part["date"].iloc[0].isoformat(),
                "to": part["date"].iloc[-1].isoformat(),
                **metrics(part["target"].astype(int), p[indices], naive),
            }
        )
    features = build_features(frame)
    eligible = features.loc[frame["date"] >= test_start].dropna()
    decisions = dict(
        zip(
            frame.loc[eligible.index, "date"],
            map(float, model.predict_proba(eligible[FEATURES])[:, 1]),
            strict=True,
        )
    )
    forecast = decisions.get(frame["date"].iloc[-1])
    return {
        "horizon": HORIZON,
        "train_n": len(development),
        "folds": folds,
        "periods": periods,
        "test": metrics(test["target"].astype(int), p, naive),
        "test_from": test_start.isoformat(),
        "test_to": test["date"].iloc[-1].isoformat(),
        "forecast": forecast,
        "forecast_date": frame["date"].iloc[-1].isoformat(),
        "features": FEATURES,
        "naive": naive,
    }, decisions
