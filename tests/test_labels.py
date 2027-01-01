import duckdb
import pandas as pd

from drivefail.labels import label_query


def test_labels() -> None:
    days = pd.date_range("2025-01-01", periods=40).date

    def drive(name: str, n: int, fails: bool = False) -> pd.DataFrame:
        flag = [0] * n
        if fails:
            flag[-1] = 1
        return pd.DataFrame({"serial_number": name, "date": days[:n], "failure": flag})

    con = duckdb.connect()
    con.register(
        "raw", pd.concat([drive("A", 21, True), drive("B", 40), drive("C", 21)])
    )
    con.execute(
        "CREATE VIEW src AS SELECT * REPLACE (CAST(date AS DATE) AS date) FROM raw"
    )
    out = con.execute(label_query("src", 14)).df()
    counts = out.groupby("serial_number").label.agg(["size", "sum"])
    assert list(counts.loc["A"]) == [20, 14]
    assert list(counts.loc["B"]) == [26, 0]
    assert list(counts.loc["C"]) == [7, 0]