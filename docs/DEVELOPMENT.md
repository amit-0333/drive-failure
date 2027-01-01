# Development

## How the project was built

| Step | Work |
|---|---|
| 1 | Processed four quarters of Backblaze data in Colab and chose two drive models |
| 2 | Explored SMART columns, built labels and features, and tested them for leakage |
| 3 | Compared a SMART rule, logistic regression and LightGBM, then ran the final test |
| 4 | Exported the model and confirmed that laptop scores match Colab |
| 5 | Added daily replay, alerts API and Docker |
| 6 | Added CI, Prefect and DVC |
| 7 | Added drift monitoring, model gate, rollback and retraining |
| 8 | Compared an online model, then added LLM tickets and the dashboard |
| 9 | Analysed missed failures and false flags, shared the export as a release, and added MLflow tracking |

## Challenges and solutions

| Challenge | Solution |
|---|---|
| Data too large for an 8 GB laptop and 2.7 GB of free Drive space | Processed one quarter at a time on Colab's temporary disk and saved only two drive models (about 21 MB per quarter) |
| The plan filtered by drive model before choosing one | Kept all models until failures were counted, then filtered |
| DuckDB could not read a temporary `.tmp` file | Gave the temporary file a `.parquet` ending |
| The feature test failed because test dates included a time | Converted them to plain dates |
| The SMART rule showed 0% caught because its scores were tied | Compared all methods at the same false alarm rates |
| The replay file had no history for early July | Added June, so 7 and 30 day changes could be calculated |
| The second drive model lacks some SMART columns | Used only shared columns in the drift test |
| A newer FastAPI broke Prefect's server | Pinned FastAPI 0.150.0 |
| The raw command timeout value was misleading in tickets | Removed it from the ticket text |
| The first LLM endpoint kept timing out | Tested the available models and switched to one that responded |
| The LLM sometimes returned an empty reply | Retried up to three times, then saved the ticket without a summary |

### Still open

- LightGBM caught 77% on validation but 57% on test, and the cause has not been checked.
- The online model performed poorly and was not improved.

## Requirements

- Python 3.13, Git, Windows PowerShell (CI runs on Ubuntu)
- Docker Desktop, only for containers
- An NVIDIA API key, only for tickets

## Setup

```powershell
git clone https://github.com/amit-0333/drive-failure.git
cd drive-failure
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev,pipeline,ui,tracking]"
```

Data and models are not in Git. Run `notebooks/drive_failure.ipynb` in Colab, then copy `export/` to `data/export/` and `selected_*.parquet` to `data/selected/`.

For tickets, create `.env` with `NVIDIA_API_KEY=your-key`. Never commit it.

## Checks

```powershell
pytest
ruff check .
```

Both also run in GitHub Actions on every push and pull request. Tests use small made-up data and a fake LLM, so they need no data files or API key.

## Order of commands

1. `python -m drivefail.score`
2. `python -m drivefail.replay`
3. `uvicorn drivefail.api:app` or `streamlit run app\dashboard.py`

Run `python -m drivefail.retrain` before `python -m drivefail.online`, because the online comparison reads the model registry.

## Experiment tracking

Each retraining run is logged to MLflow with its settings, results, model and decision. The first training in Colab is not tracked.

```powershell
mlflow ui --backend-store-uri sqlite:///data/mlflow/mlflow.db
```

Then open http://127.0.0.1:5000 and choose the `retraining` experiment.

## Roll back a model

```powershell
python -c "from drivefail.registry import REGISTRY, rollback; print(rollback(REGISTRY))"
python -m drivefail.replay
```

## Settings

| File | Controls |
|---|---|
| `configs/config.toml` | Seed, horizon, feature windows, export folder |
| `configs/retrain.toml` | Retraining dates and downsampling ratio |

Some values are still set in code: the miss cost and gate start date in `gate.py`, the drift limit in `monitor.py`, and the LLM model in `tickets.py`.

## Conventions

- Reusable code goes in `src/drivefail/`, with tests in `tests/`.
- Library versions are pinned in `pyproject.toml`. Run `pip check` after changing one.
- Commit in small steps with a clear message.

## Common problems

| Problem | Fix |
|---|---|
| API returns 503 | Run the replay first |
| `NVIDIA_API_KEY is missing` | Add it to `.env` |
| Ticket times out | The free endpoint is slow; retry or change `MODEL` |
| Prefect fails to start after an upgrade | Keep `fastapi` and `prefect` at the pinned versions |