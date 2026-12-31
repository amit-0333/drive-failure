from drivefail.config import load_config


def test_config_loads() -> None:
    cfg = load_config()
    assert cfg.horizon_days == 14
    assert cfg.feature_windows == (7, 30)