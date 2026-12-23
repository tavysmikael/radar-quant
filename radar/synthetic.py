import csv
import io

import numpy as np

from radar.ingest import COLUMNS, calendar

SEED = 417
SYMBOLS = ("LUME-SIM", "ORBE-SIM", "NEXO-SIM")


def generate(seed: int) -> bytes:
    rng = np.random.default_rng(seed)
    days = calendar().sessions_in_range("2019-01-02", "2025-12-30")
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(COLUMNS)
    close, previous = 80.0, 0.0
    for index, day in enumerate(days):
        daily = 0.00018 - 0.36 * previous + rng.normal(0, 0.009)
        if index > len(days) * 0.88:
            daily += 0.0004
        opening = close * (1 + rng.normal(0, 0.002))
        close *= 1 + daily
        writer.writerow(
            [
                day.date().isoformat(),
                round(opening, 6),
                round(max(opening, close) * 1.004, 6),
                round(min(opening, close) * 0.996, 6),
                round(close, 6),
                int(rng.lognormal(13, 0.4)),
            ]
        )
        previous = daily
    return output.getvalue().encode()
