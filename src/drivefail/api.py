from datetime import date
from pathlib import Path

import duckdb
from fastapi import FastAPI, HTTPException, Query

from drivefail.config import load_config

ALERTS = load_config().export_dir.parent / "output" / "alerts.parquet"


def create_app(alerts: Path = ALERTS) -> FastAPI:
    app = FastAPI(title="Drive failure alerts")

    def run(sql: str, params: list) -> list[tuple]:
        if not alerts.exists():
            raise HTTPException(503, "No alerts file. Run the replay first.")
        with duckdb.connect() as con:
            return con.execute(sql, [alerts.as_posix(), *params]).fetchall()

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "alerts_file": alerts.exists()}

    @app.get("/alerts")
    def get_alerts(
        day: date | None = None,
        new_only: bool = False,
        limit: int = Query(50, ge=1, le=500),
    ) -> list[dict]:
        if day is None:
            day = run("SELECT max(CAST(date AS DATE)) FROM read_parquet(?)", [])[0][0]
        rows = run(
            "SELECT serial_number, score, is_new FROM read_parquet(?) "
            "WHERE CAST(date AS DATE) = ? AND (is_new OR NOT ?) "
            "ORDER BY score DESC LIMIT ?",
            [day, new_only, limit],
        )
        return [
            {"date": str(day), "serial_number": s, "score": x, "is_new": n}
            for s, x, n in rows
        ]

    return app


app = create_app()