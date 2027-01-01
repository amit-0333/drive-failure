# Development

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
pip install -e ".[dev,pipeline,ui]"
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