from prefect import flow, task

from drivefail.retrain import run


@task
def retrain_and_gate() -> None:
    run()


@flow(log_prints=True)
def retraining_pipeline() -> None:
    retrain_and_gate()


if __name__ == "__main__":
    retraining_pipeline()