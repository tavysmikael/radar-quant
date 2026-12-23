import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.db import Quote
from radar.ingest import calendar
from radar.model import Insufficient, evaluate
from radar.simulator import SessionBar, simulate


def run(session: Session, asset_id: str, params: dict) -> dict:
    quotes = session.scalars(
        select(Quote).where(Quote.asset_id == asset_id).order_by(Quote.day)
    ).all()
    try:
        if not quotes:
            raise Insufficient("Nenhuma cotação encontrada.")
        sessions = calendar().sessions_in_range(
            quotes[0].day.isoformat(), quotes[-1].day.isoformat()
        )
        if [item.date() for item in sessions] != [q.day for q in quotes]:
            raise Insufficient("Há pregões ausentes no intervalo importado.")
        if any(q.volume <= 0 for q in quotes):
            raise Insufficient("Há pregões sem volume positivo no intervalo importado.")
        frame = pd.DataFrame(
            {
                "date": [q.day for q in quotes],
                "close": [q.close for q in quotes],
                "volume": [q.volume for q in quotes],
            }
        )
        model, predictions = evaluate(frame, params["seed"])
    except Insufficient as error:
        return {"status": "insufficient", "reason": str(error)}

    bars = [
        SessionBar(q.day, q.open, q.close)
        for q in quotes
        if model["test_from"] <= q.day.isoformat()
    ]
    signals = {day: p >= params["threshold"] for day, p in predictions.items()}
    # Start both portfolios together, at the first eligible execution.
    first_signal = signals.get(bars[0].day, False)
    bars = bars[1:]
    args = (params["fee_bps"], params["slip_bps"], params["capital"])
    strategy = simulate(bars, signals, *args, initial_position=first_signal)
    reference = simulate(bars, {}, *args, buy_hold=True)
    gross = simulate(bars, signals, 0, 0, params["capital"], initial_position=first_signal)
    gross_reference = simulate(bars, {}, 0, 0, params["capital"], buy_hold=True)
    return {
        "status": "ok",
        "model": model,
        "strategy": strategy,
        "reference": reference,
        "gross_delta": gross["return"] - gross_reference["return"],
        "net_delta": strategy["return"] - reference["return"],
        "from": bars[0].day.isoformat(),
        "to": bars[-1].day.isoformat(),
    }
