<div align="center">

# Drive Failure Early-Warning System

**Predicts which data-centre hard drives will fail in the next 14 days.**

[![CI](https://github.com/amit-0333/drive-failure/actions/workflows/ci.yml/badge.svg)](https://github.com/amit-0333/drive-failure/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.13-blue)
![LightGBM](https://img.shields.io/badge/Model-LightGBM-green)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED)

[Results](#results) · [How it works](#how-it-works) · [Demo](#demo) · [Run it](#run-it) · [Docs](#documentation) · [Limits](#limits)

</div>

![Dashboard](docs/images/dashboard.png)

## At a glance

- **Twice the failures of a SMART-value rule:** 66 of 115 caught against 33, on held-out dates.
- **1.7 false alarms per 1,000 drives per day**, with a median of 13.5 days of warning.
- **About 127 million daily drive records** processed to select the drive models.
- **End to end:** training, daily scoring, API, dashboard, monitoring, gated retraining, MLflow tracking and CI.

> This is a replay of historical [Backblaze Drive Stats](https://www.backblaze.com/cloud-storage/resources/hard-drive-test-data) data, not a live production system.

## The problem

A failed drive can mean lost data and urgent repair work. Warning a technician early lets them plan the replacement.

Two things make this hard:

1. **Failures are very rare**, so accuracy is a useless measure.
2. **Labels arrive late**: you only know a drive survived 14 days after 14 days have passed.

## Results

**Final test:** 1 July to 16 September 2026, drive model `ST12000NM0008`, 115 failed drives.

| Method | Failures caught | Drives falsely flagged | False alarms per 1,000 per day | Median warning (days) | PR-AUC |
|---|---|---|---|---|---|
| SMART rule | 33 (29%) | 59 | 2.66 | 12 | 0.037 |
| Logistic regression | 73 (63%) | 156 | 3.19 | 14 | 0.144 |
| **LightGBM** | **66 (57%)** | **97** | **1.69** | **13.5** | **0.181** |

**Honest reading**

- Both models caught far more than the rule, but also flagged more drives in total.
- LightGBM raised the fewest alarms per day. Logistic regression caught 7 more drives. At 10:1 cost (miss to false flag) they are almost equal.
- LightGBM caught 77% on validation and 57% on test. I have not checked why.

<details>
<summary><b>Retraining and online learning</b></summary>

1 August to 16 September 2026, 52 failed drives. Cost = 10 × missed + falsely flagged. Lower is better, and never alerting costs 520.

| Model | Caught | Falsely flagged | Cost | PR-AUC |
|---|---|---|---|---|
| Original LightGBM | 29 | 74 | 304 | 0.196 |
| Retrained LightGBM | 30 | 63 | 283 | 0.212 |
| Online logistic regression (River) | 4 | 27 | 507 | 0.121 |

The online model did much worse. It is a linear model compared with boosted trees, so this is not a like-for-like test of batch against online learning.
</details>

<details>
<summary><b>Drift test on a second drive model</b></summary>

Shared features only, tested on `HGST HUH721212ALN604` (63 failed drives).

| Training data | Caught | Falsely flagged | PR-AUC |
|---|---|---|---|
| Seagate only | 33 | 232 | 0.064 |
| Seagate and earlier HGST | 31 | 173 | 0.107 |

Retraining reduced false flags but did not catch more failures.
</details>

## How it works

```mermaid
flowchart LR
    subgraph Colab
        A[Backblaze CSVs] --> B[Labels and features] --> C[Training and threshold]
    end
    subgraph Laptop
        D[Daily replay] --> E[Alerts]
        E --> F[FastAPI]
        E --> G[Dashboard]
        G --> H[LLM ticket]
        I[Gated retraining] --> J[Model registry]
        J --> D
    end
    C --> J
```

### Key decisions

| Decision | Why |
|---|---|
| Split by time with 14-day gaps | A random split would leak future information |
| Drop the failure day and unknown outcomes | Keeps labels honest |
| Downsample healthy drives in training only | Evaluation keeps the real failure rate |
| Threshold chosen on validation | The test period is not used for tuning |
| Laptop scores checked against Colab | Catches training-serving mismatch (283 sampled rows, zero difference) |
| A new model must lower cost to be promoted | A bad model is blocked, and rollback is available |
| The LLM only writes a summary | Code controls the score and the action |

**Features:** current SMART values plus 7 and 30 day changes (39 in total). The most useful raw columns were reported uncorrectable errors, reallocated sectors, command timeouts and pending sectors.

## Demo

| Alerts API | Maintenance ticket |
|---|---|
| ![API](docs/images/api.png) | ![Ticket](docs/images/ticket.png) |

| Failures over time | Continuous integration |
|---|---|
| ![Failures](docs/images/failures.png) | ![CI](docs/images/ci.png) |

| Retraining run in MLflow |
|---|
| ![MLflow](docs/images/mlflow.png) |

## Run it

Python 3.13, Windows PowerShell.

**Quick start:** download `export.zip` from [Releases](https://github.com/amit-0333/drive-failure/releases/tag/v1.0) into the project folder, then run:

```powershell
Expand-Archive export.zip data\export
```

Then install (step 2) and run the replay. Step 1 is only needed to rebuild the data yourself.

**1. Get the model and data** (not stored in Git). Run `notebooks/drive_failure.ipynb` in Google Colab, then copy:

- `drive-failure/export/` to `data/export/`
- `drive-failure/data/selected_*.parquet` to `data/selected/` (retraining and online model only)

**2. Install and test**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev,pipeline,ui,tracking]"
pytest
ruff check .
```

**3. Score and explore**

```powershell
python -m drivefail.replay          # creates the alerts, run this first
streamlit run app\dashboard.py      # dashboard
uvicorn drivefail.api:app           # API docs at http://127.0.0.1:8000/docs
```

<details>
<summary><b>All other commands</b></summary>

| Task | Command |
|---|---|
| Check scores match Colab | `python -m drivefail.score` |
| Check and replay with Prefect | `python pipelines\daily.py` |
| Drift report | `python -m drivefail.monitor` |
| Test that the gate blocks a bad model | `python -m drivefail.gate` |
| Retrain behind the gate | `python -m drivefail.retrain` |
| Online comparison | `python -m drivefail.online` |
| Error analysis | `python -m drivefail.errors` |
| View retraining runs | `mlflow ui --backend-store-uri sqlite:///data/mlflow/mlflow.db` |
| Maintenance ticket | `python -m drivefail.tickets` |

Tickets need `NVIDIA_API_KEY` in a `.env` file. Never commit it. Free endpoints can be slow or unavailable.
</details>

<details>
<summary><b>Docker</b></summary>

```powershell
docker build -t drivefail .
docker run --rm -v "${PWD}\data:/app/data" drivefail python -m drivefail.replay
docker run --rm -p 127.0.0.1:8000:8000 -v "${PWD}\data:/app/data" drivefail
```
</details>

## Project structure

```text
app/          Streamlit dashboard
docs/         documentation and images
configs/      settings and retraining dates
notebooks/    Colab training notebook
pipelines/    Prefect flows
src/drivefail/  scoring, API, gate, retraining, monitoring, tracking, tickets
tests/        pytest tests
Dockerfile
dvc.yaml
```

## Documentation

- [Architecture and workflow](docs/ARCHITECTURE.md)
- [Development guide](docs/DEVELOPMENT.md)
- [What each file does](docs/FILES.md)
- [Error analysis](docs/ERROR_ANALYSIS.md)

## Limits

- Two drive models and one year of data, so failure counts are small.
- Some failed drives have no readings in the 14 days before failure, so no warning is possible.
- Risk scores are not probabilities.
- The retrained model exists only where retraining was run, and its July alerts are not a fair test.
- The August to September comparison reuses dates already seen in the final test.
- Retraining is started by hand, and DVC storage is a local folder.

## Next steps

- Test on a newer, unseen quarter.
- Use two or more years of data.
- Investigate the drop from validation to test.
- Try a tree-based online model.

## Tools

Python · DuckDB · LightGBM · scikit-learn · River · FastAPI · Streamlit · LangChain · Prefect · DVC · MLflow · Docker · GitHub Actions · pytest · ruff