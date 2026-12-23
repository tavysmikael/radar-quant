from dataclasses import dataclass
from datetime import date
from math import isfinite


@dataclass(frozen=True)
class SessionBar:
    day: date
    opening: float
    close: float


def simulate(
    bars: list[SessionBar],
    signals: dict[date, bool],
    fee_bps: float,
    slip_bps: float,
    capital: float,
    *,
    buy_hold: bool = False,
    initial_position: bool = False,
) -> dict:
    if not all(isfinite(x) and 0 <= x < 10_000 for x in (fee_bps, slip_bps)):
        raise ValueError("Custos devem ficar entre 0 e 9.999 pontos-base.")
    if not bars or not isfinite(capital) or capital <= 0:
        raise ValueError("Capital positivo e pregões são obrigatórios.")
    fee, slip = fee_bps / 10_000, slip_bps / 10_000
    cash, units, peak, drawdown = capital, 0.0, capital, 0.0
    days_in_position, total_cost = 0, 0.0
    desired = buy_hold or initial_position
    equity, trades = [], []

    def execute(day: date, price: float, buy: bool, timing: str) -> None:
        nonlocal cash, units, total_cost
        fill = price * (1 + slip if buy else 1 - slip)
        quantity = cash / (fill * (1 + fee)) if buy else units
        commission = quantity * fill * fee
        friction = commission + quantity * abs(fill - price)
        total_cost += friction
        if buy:
            units, cash = quantity, 0.0
        else:
            units, cash = 0.0, quantity * fill - commission
        trades.append(
            {
                "date": day.isoformat(),
                "side": "entrada" if buy else "saída",
                "timing": timing,
                "price": fill,
                "units": quantity,
                "cost": friction,
                "cash": cash,
            }
        )

    for i, bar in enumerate(bars):
        if i and not buy_hold:
            desired = signals.get(bars[i - 1].day, desired)
        if desired != (units > 0):
            execute(bar.day, bar.opening, desired, "abertura")
        days_in_position += int(units > 0)
        if i == len(bars) - 1 and units > 0:
            execute(bar.day, bar.close, False, "fechamento final predefinido")
        value = cash + units * bar.close
        peak = max(peak, value)
        drawdown = min(drawdown, value / peak - 1)
        equity.append({"date": bar.day.isoformat(), "value": value})
    return {
        "balance": cash,
        "return": cash / capital - 1,
        "drawdown": drawdown,
        "cost": total_cost,
        "exposure": days_in_position / len(bars),
        "trades": trades,
        "equity": equity,
    }
