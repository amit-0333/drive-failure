import numpy as np
import pandas as pd

from drivefail.gate import evaluate, passes


def test_bad_model_is_blocked() -> None:
    df = pd.DataFrame({"serial_number": ["A", "B"], "label": [1, 0]})
    good = evaluate(df, np.array([0.9, 0.1]), 0.5, {"A"})
    bad = evaluate(df, np.array([0.1, 0.9]), 0.5, {"A"})
    assert not passes(bad, good)
    assert passes(good, bad)