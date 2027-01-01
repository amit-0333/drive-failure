from datetime import date, timedelta

import pandas as pd

from drivefail.online import stream


def test_labels_are_delayed() -> None:
    days = [date(2025, 1, 1) + timedelta(days=i) for i in range(40)]

    def run(flip: bool) -> pd.Series:
        def load_day(day: date) -> pd.DataFrame:
            label = [1, 0]
            if flip and day == days[10]:
                label = [0, 1]
            return pd.DataFrame({"serial_number": ["A", "B"], "date": day,
                                 "x": [5.0, 0.0], "label": label})

        out, _ = stream(days, load_day, ["x"], 15, 1.0, 42, days[0])
        return out.set_index(["date", "serial_number"]).score

    a, b = run(False), run(True)
    early = [i for i in a.index if i[0] <= days[24]]
    assert a.loc[early].equals(b.loc[early])
    assert not a.equals(b)