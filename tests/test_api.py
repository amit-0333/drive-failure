import pandas as pd
from fastapi.testclient import TestClient

from drivefail.api import create_app


def test_alerts(tmp_path) -> None:
    path = tmp_path / "alerts.parquet"
    pd.DataFrame(
        {
            "serial_number": ["A", "B"],
            "date": pd.to_datetime(["2026-09-30", "2026-09-30"]),
            "score": [0.9, 0.95],
            "is_new": [True, False],
        }
    ).to_parquet(path, index=False)
    client = TestClient(create_app(path))

    assert [r["serial_number"] for r in client.get("/alerts").json()] == ["B", "A"]
    new = client.get("/alerts", params={"new_only": True}).json()
    assert [r["serial_number"] for r in new] == ["A"]
    assert client.get("/alerts", params={"limit": 0}).status_code == 422