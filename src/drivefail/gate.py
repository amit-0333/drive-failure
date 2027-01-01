import json
import logging
import tempfile
from pathlib import Path

import duckdb
import lightgbm
import numpy as np
import pandas as pd

from drivefail.config import load_config
from drivefail.features import feature_query
from drivefail.labels import label_query
from drivefail.registry import REGISTRY, current_dir, history, promote, register

log = logging.getLogger(__name__)
MISS_COST = 10
START = "2026-07-01"


def evaluate(df: pd.DataFrame, score: np.ndarray, threshold: float, failed: set) -> dict:
    alert = score >= threshold
    caught = set(df.serial_number[alert & (df.label == 1)]) & failed
    false = set(df.serial_number[alert & (df.label == 0)]) - caught
    cost = MISS_COST * (len(failed) - len(caught)) + len(false)
    return {"caught": len(caught), "failed": len(failed),
            "false": len(false), "cost": cost}


def passes(candidate: dict, current: dict) -> bool:
    return candidate["cost"] < current["cost"]


def load_rows(export: Path, meta: dict, horizon: int) -> tuple[pd.DataFrame, set]:
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    path = (export / "replay.parquet").as_posix()
    con.execute(f"CREATE TABLE replay AS SELECT * FROM read_parquet('{path}')")
    features = feature_query("replay", meta["raw_columns"], meta["windows_days"])
    df = con.execute(
        f"SELECT f.*, l.label FROM ({features}) f "
        f"JOIN ({label_query('replay', horizon)}) l USING (serial_number, date) "
        f"WHERE f.date >= DATE '{START}'"
    ).df()
    rows = con.execute(
        "SELECT serial_number FROM replay WHERE failure = 1 GROUP BY serial_number "
        f"HAVING min(date) >= DATE '{START}' + {horizon} "
        f"AND min(date) <= (SELECT max(date) FROM replay) - {horizon - 1}"
    ).fetchall()
    return df, {r[0] for r in rows}


def score_dir(model_dir: Path, df: pd.DataFrame, failed: set) -> dict:
    meta = json.loads((model_dir / "metadata.json").read_text(encoding="utf-8"))
    model = lightgbm.Booster(model_file=str(model_dir / "model.txt"))
    return evaluate(df, model.predict(df[meta["features"]]), meta["threshold"], failed)


def make_bad_model(folder: Path, meta: dict, seed: int) -> None:
    rng = np.random.default_rng(seed)
    x = rng.random((2000, len(meta["features"])))
    data = lightgbm.Dataset(x, label=rng.integers(0, 2, 2000),
                            feature_name=meta["features"])
    params = {"objective": "binary", "verbose": -1, "seed": seed}
    lightgbm.train(params, data, 10).save_model(str(folder / "model.txt"))
    (folder / "metadata.json").write_text(json.dumps(meta))


def run() -> None:
    cfg = load_config()
    if not history(REGISTRY):
        promote(register(cfg.export_dir, REGISTRY), REGISTRY)
    current = current_dir(REGISTRY, cfg.export_dir)
    meta = json.loads((current / "metadata.json").read_text(encoding="utf-8"))
    df, failed = load_rows(cfg.export_dir, meta, cfg.horizon_days)
    old = score_dir(current, df, failed)
    log.info("Current %s: %s", current.name, old)

    with tempfile.TemporaryDirectory() as tmp:
        make_bad_model(Path(tmp), meta, cfg.seed)
        version = register(Path(tmp), REGISTRY)
    new = score_dir(REGISTRY / version, df, failed)
    log.info("Candidate %s: %s", version, new)

    if passes(new, old):
        promote(version, REGISTRY)
        log.info("Promoted %s", version)
    else:
        log.info("Blocked %s, keeping %s", version, current.name)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    run()