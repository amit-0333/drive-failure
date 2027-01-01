import numpy as np
import pandas as pd

from drivefail.errors import SIGNALS, analyse


def test_miss_reasons() -> None:
    df = pd.DataFrame({"serial_number": ["A", "B", "C", "D"], "label": [1, 1, 1, 0]})
    for column in SIGNALS:
        df[column] = [1, 0, 1, 0]
    score = np.array([0.9, 0.1, 0.1, 0.9])
    misses, false = analyse(df, score, 0.5, {"A", "B", "C", "E"}, {"A", "B", "C"})
    assert list(misses.result) == [
        "caught",
        "missed: no error signals",
        "missed: had error signals, score too low",
        "missed: no readings",
    ]
    assert list(false.result) == ["no failure seen, no error signals"]