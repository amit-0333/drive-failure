import json
import logging
import tempfile
import tomllib
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier

from drivefail.config import ROOT, load_config
from drivefail.features import feature_query
from drivefail.gate import evaluate, passes, score_dir
from drivefail.labels import label_query
from drivefail.registry import REGISTRY, current_dir, history, promote, register
from drivefail.tracking import log_run

log = logging.getLogger(__name__)


def load_splits() -> dict:
    return tomllib.loads((ROOT / "configs" / "retrain.toml").read_text())


def gap_days(first: list[str], second: list[str]) -> int:
    return (date.fromisoformat(second[0]) - date.fromisoformat(first[1])).days - 1


def choose_threshold(df: pd.DataFrame, score: np.ndarray, failed: set) -> float:
    values = np.unique(np.quantile(score, 1 - np.logspace(-5, -1, 200)))
    return float(min(values, key=lambda t: evaluate(df, score, t, failed)["cost"]))


def build_table(con, folder: Path, meta: dict, horizon: int, out: str) -> None:
    files = (folder / "selected_*.parquet").as_posix()
    con.execute(
        f"CREATE TABLE raw AS SELECT * FROM read_parquet('{files}') "
        f"WHERE model = '{meta['drive_model']}'"
    )
    features = feature_query("raw", meta["raw_columns"], meta["windows_days"])
    con.execute(
        f"COPY (SELECT f.*, l.label FROM ({features}) f "
        f"JOIN ({label_query('raw', horizon)}) l USING (serial_number, date)) "
        f"TO '{out}' (FORMAT PARQUET)"
    )


def load_period(con, table: str, period: list[str], horizon: int):
    start, end = period
    df = con.execute(
        f"SELECT * FROM '{table}' WHERE date BETWEEN DATE '{start}' "
        f"AND DATE '{end}' ORDER BY serial_number, date"
    ).df()
    rows = con.execute(
        "SELECT serial_number FROM raw WHERE failure = 1 GROUP BY serial_number "
        f"HAVING min(date) BETWEEN DATE '{start}' + {horizon} AND DATE '{end}' + 1"
    ).fetchall()
    return df, {r[0] for r in rows}


def load_train(con, table: str, period: list[str], ratio: int, seed: int):
    base = (
        f"SELECT * FROM '{table}' "
        f"WHERE date BETWEEN DATE '{period[0]}' AND DATE '{period[1]}'"
    )
    pos = con.execute(f"SELECT count(*) FROM ({base}) WHERE label = 1").fetchone()[0]
    return con.execute(
        f"SELECT * FROM ({base}) WHERE label = 1 UNION ALL "
        f"SELECT * FROM (SELECT * FROM ({base}) WHERE label = 0 "
        f"ORDER BY hash(serial_number, date, {seed}), date LIMIT {pos * ratio}) "
        "ORDER BY serial_number, date"
    ).df()


def run() -> None:
    cfg = load_config()
    splits = load_splits()
    if not history(REGISTRY):
        promote(register(cfg.export_dir, REGISTRY), REGISTRY)
    current = current_dir(REGISTRY, cfg.export_dir)
    meta = json.loads((current / "metadata.json").read_text(encoding="utf-8"))
    features = meta["features"]
    horizon = cfg.horizon_days

    with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as con:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET preserve_insertion_order=false")
        con.execute(f"SET temp_directory='{Path(tmp).as_posix()}/spill'")
        table = (Path(tmp) / "table.parquet").as_posix()
        log.info("Building features")
        build_table(con, cfg.export_dir.parent / "selected", meta, horizon, table)

        train = load_train(
            con, table, splits["train"], splits["neg_per_pos"], cfg.seed
        )
        log.info("Training rows=%d positives=%d", len(train), train.label.sum())
        model = LGBMClassifier(
            n_estimators=200, learning_rate=0.03, num_leaves=15,
            min_child_samples=100, reg_lambda=1.0, random_state=cfg.seed,
            n_jobs=2, deterministic=True, force_col_wise=True, verbose=-1)
        model.fit(train[features], train.label)

        val, val_failed = load_period(con, table, splits["val"], horizon)
        score = model.predict_proba(val[features])[:, 1]
        threshold = choose_threshold(val, score, val_failed)

        candidate = Path(tmp) / "candidate"
        candidate.mkdir()
        model.booster_.save_model(str(candidate / "model.txt"))
        new_meta = meta | {"threshold": threshold, "trained_until": splits["train"][1]}
        (candidate / "metadata.json").write_text(json.dumps(new_meta, indent=2))
        version = register(candidate, REGISTRY)

        test, failed = load_period(con, table, splits["gate"], horizon)
        old = score_dir(current, test, failed)
        new = score_dir(REGISTRY / version, test, failed)

    log.info("Current %s: %s", current.name, old)
    log.info("Candidate %s: %s", version, new)
    promoted = passes(new, old)
    if promoted:
        promote(version, REGISTRY)
        log.info("Promoted %s", version)
    else:
        log.info("Blocked %s, keeping %s", version, current.name)

    params = {
        "current_version": current.name,
        "candidate_version": version,
        "train": " to ".join(splits["train"]),
        "val": " to ".join(splits["val"]),
        "gate": " to ".join(splits["gate"]),
        "neg_per_pos": splits["neg_per_pos"],
        "threshold": threshold,
    }
    run_id = log_run(
        cfg.export_dir.parent / "mlflow", params, old, new, promoted,
        REGISTRY / version,
    )
    log.info("MLflow run %s", run_id)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    run()