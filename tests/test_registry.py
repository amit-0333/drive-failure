from drivefail.registry import current_dir, promote, rollback


def test_rollback(tmp_path) -> None:
    assert current_dir(tmp_path, tmp_path / "x") == tmp_path / "x"
    promote("v1", tmp_path)
    promote("v2", tmp_path)
    assert rollback(tmp_path) == "v1"
    assert current_dir(tmp_path, tmp_path / "x") == tmp_path / "v1"