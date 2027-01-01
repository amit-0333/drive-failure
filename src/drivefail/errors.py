import json
import logging

import duckdb
import lightgbm
import numpy as np
import pandas as pd

from drivefail.config import load_config
from drivefail.gate import load_rows

log = logging.getLogger(__name__)
SIGNALS = [f"smart_{i}_raw" for i in (5, 187, 188, 197, 198)]


def analyse(
    df: pd.DataFrame,
    score: np.ndarray,
    threshold: float,
    failed: set,
    ever_failed: set,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = df.assign(score=score, signal=(df[SIGNALS] > 0).any(axis=1))

    window = df[df.label == 1].groupby("serial_number").agg(
        days_seen=("label", "size"),
        max_score=("score", "max"),
        signal=("signal", "max"),
    )
    misses = window.reindex(sorted(failed))
    misses["days_seen"] = misses.days_seen.fillna(0).astype(int)
    misses["result"] = "missed: had error signals, score too low"
    misses.loc[~misses.signal.eq(True), "result"] = "missed: no error signals"
    misses.loc[misses.days_seen == 0, "result"] = "missed: no readings"
    misses.loc[misses.max_score >= threshold, "result"] = "caught"

    caught = set(misses.index[misses.result == "caught"])
    alerts = df[(df.score >= threshold) & (df.label == 0)]
    alerts = alerts[~alerts.serial_number.isin(caught)]
    false = alerts.groupby("serial_number").agg(signal=("signal", "max"))
    false["result"] = "no failure seen, no error signals"
    false.loc[false.signal.eq(True), "result"] = "no failure seen, has error signals"
    false.loc[false.index.isin(ever_failed), "result"] = "failed, but flagged too early"
    return misses, false


def run() -> None:
    cfg = load_config()
    export = cfg.export_dir
    meta = json.loads((export / "metadata.json").read_text(encoding="utf-8"))
    model = lightgbm.Booster(model_file=str(export / "model.txt"))
    df, failed = load_rows(export, meta, cfg.horizon_days)

    with duckdb.connect() as con:
        rows = con.execute(
            "SELECT DISTINCT serial_number FROM read_parquet(?) WHERE failure = 1",
            [(export / "replay.parquet").as_posix()],
        ).fetchall()
    ever_failed = {r[0] for r in rows}

    score = model.predict(df[meta["features"]])
    misses, false = analyse(df, score, meta["threshold"], failed, ever_failed)

    out = export.parent / "monitoring"
    out.mkdir(exist_ok=True)
    misses.to_csv(out / "failed_drives.csv")
    false.to_csv(out / "false_flags.csv")

    log.info("Failed drives:\n%s", misses.result.value_counts().to_string())
    log.info(
        "Average days seen before failure:\n%s",
        misses.groupby("result").days_seen.mean().round(1).to_string(),
    )
    log.info("Falsely flagged drives:\n%s", false.result.value_counts().to_string())


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    run()