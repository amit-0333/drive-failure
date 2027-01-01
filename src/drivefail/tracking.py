from pathlib import Path


def log_run(
    folder: Path,
    params: dict,
    current: dict,
    candidate: dict,
    promoted: bool,
    model_dir: Path,
) -> str:
    import mlflow

    folder.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri(f"sqlite:///{(folder / 'mlflow.db').resolve().as_posix()}")
    if mlflow.get_experiment_by_name("retraining") is None:
        artifacts = (folder / "artifacts").resolve().as_uri()
        mlflow.create_experiment("retraining", artifact_location=artifacts)
    mlflow.set_experiment("retraining")

    with mlflow.start_run() as run:
        mlflow.log_params(params)
        for name, result in (("current", current), ("candidate", candidate)):
            mlflow.log_metrics({f"{name}_{k}": v for k, v in result.items()})
        mlflow.set_tag("decision", "promoted" if promoted else "blocked")
        mlflow.log_artifacts(str(model_dir), "model")
    return run.info.run_id