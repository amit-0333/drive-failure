import json
import logging

import duckdb
import numpy as np
import pandas as pd

from drivefail.config import load_config

log = logging.getLogger(__name__)
LIMIT = 0.2


def psi(reference: pd.Series, current: pd.Series) -> float:
    reference, current = reference.dropna(), current.dropna()
    if reference.empty or current.empty:
        return float("nan")
    edges = np.unique(np.quantile(reference, np.linspace(0.1, 0.9, 9)))

    def share(values: pd.Series) -> np.ndarray:
        bins = np.digitize(values, edges, right=True)
        counts = np.bincount(bins, minlength=len(edges) + 1)
        return np.clip(counts / len(values), 1e-4, None)

    old, new = share(reference), share(current)
    return float(np.sum((new - old) * np.log(new / old)))


def run() -> None:
    export = load_config().export_dir
    meta = json.loads((export / "metadata.json").read_text(encoding="utf-8"))
    columns = meta["raw_columns"]

    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    path = (export / "replay.parquet").as_posix()
    con.execute(f"CREATE VIEW replay AS SELECT * FROM read_parquet('{path}')")
    select = f"SELECT {', '.join(columns)} FROM replay"
    reference = con.execute(f"{select} WHERE date < DATE '2026-07-01'").df()
    current = con.execute(
        f"{select} WHERE date > (SELECT max(date) FROM replay) - 30"
    ).df()

    report = pd.DataFrame(
        {"column": columns, "psi": [psi(reference[c], current[c]) for c in columns]}
    ).sort_values("psi", ascending=False)
    report["drift"] = report.psi > LIMIT

    out = export.parent / "monitoring"
    out.mkdir(exist_ok=True)
    report.to_csv(out / "drift.csv", index=False)
    log.info("\n%s", report.round(4).to_string(index=False))
    log.info("Columns with drift: %d of %d", report.drift.sum(), len(report))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    run()