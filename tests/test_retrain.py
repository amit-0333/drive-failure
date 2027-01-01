from drivefail.retrain import gap_days, load_splits


def test_periods_have_gaps() -> None:
    splits = load_splits()
    assert gap_days(splits["train"], splits["val"]) >= 14
    assert gap_days(splits["val"], splits["gate"]) >= 14