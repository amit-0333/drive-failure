# What Each File Does

## Source code (`src/drivefail/`)

| File | Task |
|---|---|
| `config.py` | Loads settings |
| `features.py` | Builds current values and 7 and 30 day changes |
| `labels.py` | Builds the 14 day failure labels |
| `score.py` | Checks laptop scores against Colab |
| `replay.py` | Scores day by day and saves alerts |
| `api.py` | Serves `/health` and `/alerts` |
| `registry.py` | Stores model versions, promotes and rolls back |
| `gate.py` | Compares models and blocks a worse one |
| `retrain.py` | Trains a new model and sends it through the gate |
| `tracking.py` | Logs retraining runs to MLflow |
| `errors.py` | Analyses missed failures and false flags |
| `monitor.py` | Reports data drift (PSI) |
| `online.py` | Compares an online model with the batch models |
| `tickets.py` | Writes maintenance tickets with an LLM summary |
| `dashboard_data.py` | Reads data for the dashboard |
| `__init__.py` | Marks the folder as a package |

## App and pipelines

| File | Task |
|---|---|
| `app/dashboard.py` | Streamlit page: alerts, charts, ticket, play |
| `pipelines/daily.py` | Prefect flow: score check, then replay |
| `pipelines/retraining.py` | Prefect flow: gated retraining |

## Tests (`tests/`)

| File | Checks |
|---|---|
| `test_config.py` | Settings load |
| `test_features.py` | No future data in features |
| `test_labels.py` | Label rules |
| `test_replay.py` | Alert selection and new flags |
| `test_api.py` | Alert order, filter and limits |
| `test_registry.py` | Rollback |
| `test_gate.py` | A worse model is blocked |
| `test_retrain.py` | Date gaps between periods |
| `test_tracking.py` | A retraining run is logged |
| `test_errors.py` | Reasons for missed failures |
| `test_monitor.py` | Drift score |
| `test_online.py` | Labels are delayed |
| `test_tickets.py` | The LLM cannot change the decision |

## Project files

| File | Task |
|---|---|
| `README.md` | Project summary and results |
| `docs/` | Architecture, development, file guide, images |
| `notebooks/drive_failure.ipynb` | Colab data processing and training |
| `configs/*.toml` | Settings |
| `pyproject.toml` | Dependencies and tool settings |
| `Dockerfile`, `.dockerignore` | Container for the API and replay |
| `.github/workflows/ci.yml` | Lint and tests on GitHub |
| `dvc.yaml`, `dvc.lock` | Replay step and its recorded versions |
| `data/export.dvc` | Pointer to the exported model and data |
| `.dvc/`, `.dvcignore` | DVC settings |
| `.gitignore`, `data/**/.gitignore` | Keeps data and secrets out of Git |