from datetime import date
from pathlib import Path

import duckdb
import pandas as pd


def alert_days(alerts: Path) -> list[date]:
    with duckdb.connect() as con:
        rows = con.execute(
            "SELECT DISTINCT CAST(date AS DATE) AS d FROM read_parquet(?) ORDER BY d",
            [alerts.as_posix()],
        ).fetchall()
    return [r[0] for r in rows]


def alerts_on(alerts: Path, day: date) -> pd.DataFrame:
    with duckdb.connect() as con:
        return con.execute(
            "SELECT serial_number, score, is_new FROM read_parquet(?) "
            "WHERE CAST(date AS DATE) = ? ORDER BY is_new DESC, score DESC",
            [alerts.as_posix(), day],
        ).df()


def history(replay: Path, serial: str, day: date) -> pd.DataFrame:
    with duckdb.connect() as con:
        return con.execute(
            "SELECT CAST(date AS DATE) AS date, smart_5_raw, smart_187_raw, "
            "smart_197_raw FROM read_parquet(?) WHERE serial_number = ? "
            "AND CAST(date AS DATE) BETWEEN CAST(? AS DATE) - 60 AND ? "
            "ORDER BY date",
            [replay.as_posix(), serial, day, day],
        ).df()