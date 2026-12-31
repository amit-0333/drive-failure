import pandas as pd

from drivefail.replay import pick_alerts


def test_pick_alerts() -> None:
    scores = pd.DataFrame(
        {"serial_number": ["A", "B", "C"], "score": [0.9, 0.5, 0.8]}
    )
    alerts = pick_alerts(scores, threshold=0.8, seen={"A"})
    assert list(alerts.serial_number) == ["A", "C"]
    assert list(alerts.is_new) == [False, True]