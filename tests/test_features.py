import duckdb
import pandas as pd

from drivefail.features import feature_query


def test_features_use_past_days_only() -> None:
    days = pd.date_range("2025-01-01", periods=20)
    frame = pd.DataFrame(
        {"serial_number": "A", "date": days, "x": [float(i * i) for i in range(20)]}
    )
    con = duckdb.connect()

    def run(data: pd.DataFrame) -> pd.DataFrame:
        con.register("raw", data)
        con.execute(
            "CREATE OR REPLACE VIEW src AS "
            "SELECT * REPLACE (CAST(date AS DATE) AS date) FROM raw"
        )
        out = con.execute(feature_query("src", ["x"], [7])).df()
        return out.sort_values("date").reset_index(drop=True)

    full = run(frame)
    assert full.x_chg7[10] == 100 - 9
    assert full.x_chg7[:7].isna().all()
    pd.testing.assert_frame_equal(run(frame.iloc[:12]), full.iloc[:12])
    gap = run(frame.drop(index=3))
    assert pd.isna(gap.loc[gap.date == days[10], "x_chg7"].iloc[0])