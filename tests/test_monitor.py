import pandas as pd

from drivefail.monitor import LIMIT, psi


def test_psi() -> None:
    old = pd.Series([0.0] * 95 + [1.0] * 5)
    assert psi(old, old) == 0
    assert psi(old, pd.Series([0.0] * 50 + [1.0] * 50)) > LIMIT