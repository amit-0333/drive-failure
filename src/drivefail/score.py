"""Score the replay file and compare with the Colab scores."""

import json
import logging

import duckdb
import lightgbm
import numpy as np

from drivefail.config import load_config
from drivefail.features import feature_query

log = logging.getLogger(__name__)


def verify() -> None:
    export = load_config().export_dir
    meta = json.loads((export / "metadata.json").read_text(encoding="utf-8"))
    model = lightgbm.Booster(model_file=str(export / "model.txt"))

    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    replay = (export / "replay.parquet").as_posix()
    expected = (export / "expected_scores.csv").as_posix()
    con.execute(f"CREATE VIEW replay AS SELECT * FROM read_parquet('{replay}')")
    con.execute(
        "CREATE VIEW expected AS SELECT serial_number, CAST(date AS DATE) AS date, "
        f"score FROM read_csv_auto('{expected}')"
    )

    features = feature_query("replay", meta["raw_columns"], meta["windows_days"])
    df = con.execute(
        f"SELECT f.*, e.score FROM ({features}) f "
        "JOIN expected e USING (serial_number, date)"
    ).df()
    total = con.execute("SELECT count(*) FROM expected").fetchone()[0]
    if total == 0 or len(df) != total:
        raise ValueError(f"matched {len(df)} of {total} rows")

    diff = np.abs(model.predict(df[meta["features"]]) - df["score"].to_numpy()).max()
    log.info("Rows checked: %d, largest difference: %.2e", total, diff)
    if diff > 1e-8:
        raise ValueError("Laptop scores do not match Colab")
    log.info("Scores match Colab")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    verify()