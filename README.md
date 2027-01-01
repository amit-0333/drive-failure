# Drive Failure Early-Warning System

Predicts which data-centre hard drives will fail in the next 14 days, from daily SMART readings.

This is a **replay of historical data**, not a live production system. Data: [Backblaze Drive Stats](https://www.backblaze.com/cloud-storage/resources/hard-drive-test-data).

![Dashboard](docs/images/dashboard.png)

## Results

Final test, 1 July to 16 September 2026, 115 failed drives (`ST12000NM0008`):

| Method | Caught | Drives falsely flagged | False alarms per 1,000 drives per day | Median warning (days) | PR-AUC |
|---|---|---|---|---|---|
| SMART rule | 33 (29%) | 59 | 2.66 | 12 | 0.037 |
| Logistic regression | 73 (63%) | 156 | 3.19 | 14 | 0.144 |
| **LightGBM** | **66 (57%)** | **97** | **1.69** | **13.5** | **0.181** |

- Both models caught more than the SMART rule, and also flagged more drives.
- LightGBM raised fewer false alarms, but logistic regression caught more failures. There is no clear winner at a cost of 10 (miss) to 1 (false flag).
- LightGBM caught 77% on validation and 57% on test. The cause has not been checked.
- Warning days are measured inside the 14-day window, so they cannot exceed 14.

### Retraining, batch and online

1 August to 16 September 2026, 52 failed drives. Cost = 10 × missed drives + falsely flagged drives (lower is better).

| Model | Caught | Falsely flagged | Cost | PR-AUC |
|---|---|---|---|---|
| Original LightGBM | 29 | 74 | 304 | 0.196 |
| Retrained LightGBM | 30 | 63 | 283 | 0.212 |
| Online logistic regression (River) | 4 | 27 | 507 | 0.121 |

The online model did much worse. It is a linear model compared with boosted trees, so this is not a like-for-like test of batch against online learning. Never alerting would cost 520.

### Second drive model (drift test)

A model using shared features only, tested on `HGST HUH721212ALN604` (63 failed drives):

| | Caught | Falsely flagged | PR-AUC |
|---|---|---|---|
| Trained on Seagate only | 33 | 232 | 0.064 |
| Retrained with earlier HGST data | 31 | 173 | 0.107 |

Retraining reduced false flags but did not catch more failures.

## How it works

```mermaid
flowchart LR
    A[Backblaze CSVs] --> B[Colab: labels, features, training]
    B --> C[Model, threshold, replay data]
    C --> D[Daily replay]
    D --> E[Alerts]
    E --> F[FastAPI]
    E --> G[Streamlit dashboard]
    G --> H[LLM ticket]
    C --> I[Gated retraining and rollback]
    I --> D
```

- **Label:** 1 if the drive fails on a day from `t+1` to `t+14`. The failure day and unknown outcomes are dropped.
- **Features:** current SMART values and 7 and 30 day changes, using past data only (39 features).
- **Splits:** by time, with gaps of at least 14 days. Only training data is downsampled.
- **Gate:** a new model replaces the current one only if its cost is lower.
- **LLM:** code writes the drive, score and action. The model only writes the summary, which should be checked.

## Screenshots

![Failures per month](docs/images/failures.png)
![Alerts API](docs/images/api.png)
![Maintenance ticket](docs/images/ticket.png)
![CI](docs/images/ci.png)

## Run it

Needs Python 3.13. Commands are for Windows PowerShell.

**1. Get the model and data.** They are not stored in Git. Run `notebooks/drive_failure.ipynb` in Google Colab, then copy:

- `drive-failure/export/` to `data/export/`
- `drive-failure/data/selected_*.parquet` to `data/selected/` (only needed for retraining and the online model)

**2. Install.**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev,pipeline,ui]"
pytest
ruff check .
```

**3. Use.**

| Task | Command |
|---|---|
| Check scores match Colab | `python -m drivefail.score` |
| Replay day by day | `python -m drivefail.replay` |
| Alerts API | `uvicorn drivefail.api:app` |
| Dashboard | `streamlit run app\dashboard.py` |
| Check and replay (Prefect) | `python pipelines\daily.py` |
| Drift report | `python -m drivefail.monitor` |
| Check the gate blocks a bad model | `python -m drivefail.gate` |
| Retrain with gate | `python -m drivefail.retrain` |
| Online comparison | `python -m drivefail.online` |
| Maintenance ticket | `python -m drivefail.tickets` |

Run the replay before the API, dashboard or ticket.

Tickets need `NVIDIA_API_KEY` in a `.env` file. Never commit that file. Free endpoints can be slow or unavailable.

**Docker:**

```powershell
docker build -t drivefail .
docker run --rm -v "${PWD}\data:/app/data" drivefail python -m drivefail.replay
docker run --rm -p 127.0.0.1:8000:8000 -v "${PWD}\data:/app/data" drivefail
```

## Limits

- Two drive models and one year of data, so the failure counts are small.
- Some failed drives have no readings in the 14 days before failure, so they cannot be warned about.
- Risk scores are not probabilities.
- The retrained model exists only where retraining was run. Its July alerts are not a fair test, because it learned from later data.
- The August to September comparison reuses dates already seen in the final test.
- Retraining is started by hand, not on a schedule.
- DVC storage is a local folder, so others cannot pull the data from it.

## Tools

Python, DuckDB, LightGBM, scikit-learn, River, FastAPI, Streamlit, LangChain, Prefect, DVC, Docker, GitHub Actions, pytest, ruff.