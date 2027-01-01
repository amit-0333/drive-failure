import json
import logging
import tempfile
import time
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

import duckdb
import lightgbm
import numpy as np
import pandas as pd
from river import drift, linear_model, preprocessing
from sklearn.metrics import average_precision_score

from drivefail.config import load_config
from drivefail.gate import evaluate
from drivefail.registry import REGISTRY, history
from drivefail.retrain import build_table, choose_threshold, load_period, load_splits

log = logging.getLogger(__name__)
NEG_FRACTION = 0.02


def to_dicts(df: pd.DataFrame, features: list[str]) -> list[dict]:
    x = np.nan_to_num(df[features].to_numpy(float))
    x = np.sign(x) * np.log1p(np.abs(x))
    return [dict(zip(features, row)) for row in x.tolist()]


def stream(
    days: list[date],
    load_day: Callable[[date], pd.DataFrame],
    features: list[str],
    delay: int,
    neg_fraction: float,
    seed: int,
    score_from: date,
) -> tuple[pd.DataFrame, list[date]]:
    model = preprocessing.StandardScaler() | linear_model.LogisticRegression()
    detector = drift.ADWIN()
    rng = np.random.default_rng(seed)
    pending: dict[date, pd.DataFrame] = {}
    scored, changes = [], []

    for day in days:
        ready = [d for d in pending if d <= day - timedelta(days=delay)]
        for old_day in ready:
            old = pending.pop(old_day)
            for x, y in zip(to_dicts(old, features), old.label):
                p = model.predict_proba_one(x).get(True, 0.0)
                detector.update(abs(int(y) - p))
                if detector.drift_detected:
                    changes.append(day)
                model.learn_one(x, bool(y))

        df = load_day(day)
        if day >= score_from:
            score = [model.predict_proba_one(x).get(True, 0.0)
                     for x in to_dicts(df, features)]
            scored.append(df[["serial_number", "date", "label"]].assign(score=score))
        keep = (df.label == 1) | (rng.random(len(df)) < neg_fraction)
        pending[day] = df[keep]

    return pd.concat(scored, ignore_index=True), changes


def between(df: pd.DataFrame, period: list[str]) -> pd.DataFrame:
    dates = pd.to_datetime(df.date)
    return df[(dates >= period[0]) & (dates <= period[1])]


def run() -> None:
    cfg = load_config()
    splits = load_splits()
    versions = history(REGISTRY)
    meta = json.loads((REGISTRY / versions[0] / "metadata.json").read_text())
    features, horizon = meta["features"], cfg.horizon_days

    with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as con:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET preserve_insertion_order=false")
        con.execute(f"SET temp_directory='{Path(tmp).as_posix()}/spill'")
        path = (Path(tmp) / "table.parquet").as_posix()
        log.info("Building features")
        build_table(con, cfg.export_dir.parent / "selected", meta, horizon, path)
        con.execute(f"CREATE TABLE feats AS SELECT * FROM '{path}' ORDER BY date")

        span = [date.fromisoformat(splits["train"][0]),
                date.fromisoformat(splits["gate"][1])]
        days = [r[0] for r in con.execute(
            "SELECT DISTINCT date FROM feats WHERE date BETWEEN ? AND ? ORDER BY date",
            span).fetchall()]

        def load_day(day: date) -> pd.DataFrame:
            return con.execute(
                "SELECT * FROM feats WHERE date = ? ORDER BY serial_number", [day]
            ).df()

        log.info("Streaming %d days", len(days))
        started = time.perf_counter()
        scored, changes = stream(
            days, load_day, features, horizon + 1, NEG_FRACTION, cfg.seed,
            date.fromisoformat(splits["val"][0]))
        seconds = time.perf_counter() - started

        _, val_failed = load_period(con, path, splits["val"], horizon)
        test, failed = load_period(con, path, splits["gate"], horizon)

    val = between(scored, splits["val"])
    threshold = choose_threshold(val, val.score.to_numpy(), val_failed)
    online = between(scored, splits["gate"])
    if len(online) != len(test):
        raise ValueError("Online and batch are not using the same rows")

    rows = {}
    for name, version in (("batch_original", versions[0]),
                          ("batch_current", versions[-1])):
        info = json.loads((REGISTRY / version / "metadata.json").read_text())
        model = lightgbm.Booster(model_file=str(REGISTRY / version / "model.txt"))
        score = model.predict(test[info["features"]])
        rows[name] = evaluate(test, score, info["threshold"], failed)
        rows[name]["pr_auc"] = average_precision_score(test.label, score)
    rows["online"] = evaluate(online, online.score.to_numpy(), threshold, failed)
    rows["online"]["pr_auc"] = average_precision_score(online.label, online.score)

    report = pd.DataFrame(rows).T
    out = cfg.export_dir.parent / "monitoring"
    out.mkdir(exist_ok=True)
    report.to_csv(out / "online_vs_batch.csv")
    log.info("\n%s", report.round(3).to_string())
    log.info("ADWIN changes: %s", [str(d) for d in changes])
    log.info("Online stream time: %.0f seconds", seconds)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    run()