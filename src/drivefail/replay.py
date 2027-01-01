import json
import logging
from datetime import date, timedelta

import duckdb
import lightgbm
import pandas as pd

from drivefail.config import load_config
from drivefail.features import feature_query
from drivefail.registry import REGISTRY, current_dir

log = logging.getLogger(__name__)


def pick_alerts(scores: pd.DataFrame, threshold: float, seen: set[str]) -> pd.DataFrame:
    alerts = scores[scores.score >= threshold].copy()
    alerts["is_new"] = ~alerts.serial_number.isin(seen)
    return alerts.sort_values("score", ascending=False)


def replay() -> None:
    export = load_config().export_dir
    model_dir = current_dir(REGISTRY, export)
    meta = json.loads((model_dir / "metadata.json").read_text(encoding="utf-8"))
    model = lightgbm.Booster(model_file=str(model_dir / "model.txt"))

    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    path = (export / "replay.parquet").as_posix()
    con.execute(f"CREATE TABLE replay AS SELECT * FROM read_parquet('{path}')")

    first, last = con.execute("SELECT min(date), max(date) FROM replay").fetchone()
    day: date = first + timedelta(days=max(meta["windows_days"]))
    query = feature_query("replay", meta["raw_columns"], meta["windows_days"])
    query += " WHERE c.date = ? AND c.failure = 0"

    seen: set[str] = set()
    results = []
    while day <= last:
        df = con.execute(query, [day]).df()
        if df.empty:
            log.warning("%s: no data", day)
        else:
            df["score"] = model.predict(df[meta["features"]])
            alerts = pick_alerts(
                df[["serial_number", "date", "score"]], meta["threshold"], seen
            )
            seen.update(alerts.serial_number)
            results.append(alerts)
            log.info(
                "%s: drives=%d alerts=%d new=%d",
                day, len(df), len(alerts), alerts.is_new.sum(),
            )
        day += timedelta(days=1)

    out = export.parent / "output"
    out.mkdir(exist_ok=True)
    pd.concat(results).to_parquet(out / "alerts.parquet", index=False)
    log.info("Days=%d, drives ever alerted=%d", len(results), len(seen))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    replay()