# Architecture and Workflow

## Overview

Training runs once in Google Colab. Everything else runs on a laptop from the exported files. All scoring is a replay of historical data.

```mermaid
flowchart TB
    subgraph Colab[Google Colab]
        raw[Backblaze daily CSVs] --> sel[Selected drive models, Parquet]
        sel --> lab[Labels and features] --> train[Train and choose threshold]
        train --> exp[Export: model, metadata, replay, expected scores]
    end
    subgraph Laptop
        exp --> score[Score check]
        exp --> replay[Daily replay]
        reg[Model registry] --> replay
        replay --> alerts[alerts.parquet]
        alerts --> api[FastAPI]
        alerts --> dash[Streamlit dashboard]
        dash --> llm[LLM ticket]
        sel -. downloaded .-> retrain[Retraining] --> gate{Lower cost?}
        gate -- yes --> reg
        gate -- no --> keep[Keep current model]
    end
```

## Data flow

| Stage | Input | Output |
|---|---|---|
| Training (Colab) | Backblaze CSVs | `data/export/`, `selected_*.parquet` |
| Score check | `data/export/` | Pass or fail |
| Replay | Current model and `replay.parquet` | `data/output/alerts.parquet` |
| API and dashboard | Alerts and replay data | Alerts, charts, tickets |
| Monitoring | `replay.parquet` | `data/monitoring/drift.csv` |
| Retraining | `data/selected/` | A new version in `data/registry/` |

## Workflows

### Daily scoring (`pipelines/daily.py`)

1. Check that laptop scores match the Colab scores. If not, stop.
2. Score each day using only that day and earlier.
3. Alert where the score reaches the threshold, and mark first-time drives as new.
4. Save the alerts.

The score check tests the original exported model, while the replay uses the current registry model.

### Retraining (`pipelines/retraining.py`)

| Step | Dates (`configs/retrain.toml`) |
|---|---|
| Train | 31 Oct 2025 to 31 May 2026 |
| Choose threshold | 15 Jun to 15 Jul 2026 |
| Compare with the current model | 1 Aug to 16 Sep 2026 |

The new model is promoted only if `cost = 10 x missed failures + falsely flagged drives` is lower. Otherwise the current model stays. It can be rolled back.

### Ticket

Code reads the alert and readings, then writes the drive, date, score and action. The LLM writes only a short summary. An empty reply is tried up to three times.

## Rules that protect the results

- Label is 1 if the drive fails on a day from `t+1` to `t+14`.
- The failure day and unknown outcomes are dropped.
- Features use day `t` and earlier.
- Splits are by time, with gaps of at least 14 days.
- Only training data is downsampled.
- The online model gets a label only after day `t+14` has passed.