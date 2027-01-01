from prefect import flow, task

from drivefail.replay import replay
from drivefail.score import verify


@task
def check_model() -> None:
    verify()


@task
def score_days() -> None:
    replay()


@flow(log_prints=True)
def daily_pipeline() -> None:
    check_model()
    score_days()


if __name__ == "__main__":
    daily_pipeline()