import argparse
import json
import math
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from radar.db import Asset, Experiment, Result, engine
from radar.experiment import run
from radar.ingest import ingest
from radar.synthetic import SEED, SYMBOLS, generate


def revision() -> str:
    if os.getenv("RADAR_REVISION"):
        return os.environ["RADAR_REVISION"]
    try:
        git = ["git", "--no-optional-locks"]
        sha = subprocess.check_output(
            [*git, "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True
        )
        dirty = subprocess.check_output([*git, "status", "--porcelain"], text=True)
        return sha.strip() + ("-dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def record(session: Session, asset_id: str, params: dict) -> dict:
    asset = session.get(Asset, asset_id)
    if asset is None:
        raise ValueError("Série inexistente.")
    payload = run(session, asset_id, params)
    identity = str(uuid4())
    created = datetime.now(timezone.utc).isoformat()
    session.add(
        Experiment(
            id=identity,
            asset_id=asset_id,
            created_at=created,
            parameters={**params, "revision": revision(), "data": asset.provenance},
        )
    )
    session.flush()
    session.add(Result(experiment_id=identity, payload=payload))
    return {
        "id": identity,
        "asset_id": asset_id,
        **{
            key: payload[key]
            for key in ("status", "net_delta", "gross_delta", "reason")
            if key in payload
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Laboratório Radar Quant")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo")
    replay = commands.add_parser("replay")
    replay.add_argument("experiment_id")
    local = commands.add_parser("import")
    local.add_argument("csv", type=Path)
    local.add_argument("--symbol", required=True)
    for name in ("source", "terms", "source-date"):
        local.add_argument(f"--{name}", required=True)
    local.add_argument(
        "--redistribution", choices=["allowed", "forbidden", "unknown"], required=True
    )
    local.add_argument("--price-basis", choices=["raw", "adjusted"], required=True)
    exp = commands.add_parser("run")
    exp.add_argument("asset_id")
    for name, default in (
        ("threshold", 0.5),
        ("fee-bps", 12.0),
        ("slip-bps", 8.0),
        ("capital", 10000.0),
    ):
        exp.add_argument(f"--{name}", type=float, default=default)
    exp.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    defaults = {
        "threshold": 0.5,
        "fee_bps": 12.0,
        "slip_bps": 8.0,
        "capital": 10000.0,
        "seed": SEED,
    }
    try:
        with Session(engine()) as session, session.begin():
            output: list[dict] | dict
            if args.command == "demo":
                output = []
                for index, symbol in enumerate(SYMBOLS):
                    seed = SEED + index
                    asset = ingest(
                        session,
                        generate(seed),
                        symbol,
                        "demo",
                        {
                            "source": "Gerador sintético Radar Quant",
                            "seed": seed,
                            "source_date": "2025-12-30",
                            "terms": "Série artificial sem dados de terceiros",
                            "redistribution": "allowed",
                            "price_basis": "synthetic",
                        },
                    )
                    output.append(record(session, asset, {**defaults, "fee_bps": 25.0}))
            elif args.command == "replay":
                saved = session.get(Experiment, args.experiment_id)
                if saved is None:
                    raise ValueError("Experimento inexistente.")
                if saved.parameters["revision"] != revision():
                    raise ValueError(
                        "Execute na revisão registrada antes de reproduzir o experimento."
                    )
                params = {key: saved.parameters[key] for key in defaults}
                output = record(session, saved.asset_id, params)
            elif args.command == "import":
                source_date = datetime.strptime(args.source_date, "%Y-%m-%d").date()
                asset = ingest(
                    session,
                    args.csv.read_bytes(),
                    args.symbol,
                    "local",
                    {
                        "source": args.source,
                        "terms": args.terms,
                        "source_date": source_date.isoformat(),
                        "redistribution": args.redistribution,
                        "price_basis": args.price_basis,
                    },
                )
                output = {"asset_id": asset}
            else:
                params = {key: getattr(args, key) for key in defaults}
                if not all(math.isfinite(value) for value in params.values()):
                    raise ValueError("Parâmetros devem ser finitos.")
                if not (
                    0 <= args.threshold <= 1
                    and args.capital > 0
                    and 0 <= args.seed < 2**32
                    and 0 <= args.fee_bps < 10000
                    and 0 <= args.slip_bps < 10000
                ):
                    raise ValueError("Parâmetros fora dos limites.")
                output = record(session, args.asset_id, params)
        print(json.dumps(output, ensure_ascii=False, indent=2))
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
