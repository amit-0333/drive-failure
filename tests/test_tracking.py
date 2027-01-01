import pytest

from drivefail.tracking import log_run


def test_run_is_logged(tmp_path) -> None:
    mlflow = pytest.importorskip("mlflow")
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    (model_dir / "model.txt").write_text("x")
    run_id = log_run(
        tmp_path / "mlflow", {"train_end": "2026-05-31"},
        {"cost": 304}, {"cost": 283}, True, model_dir,
    )
    run = mlflow.get_run(run_id)
    assert run.data.metrics["candidate_cost"] == 283
    assert run.data.tags["decision"] == "promoted"