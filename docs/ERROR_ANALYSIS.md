# Error Analysis

Final test, 1 July to 16 September 2026, original LightGBM model.

## Failed drives (115)

| Result | Drives |
|---|---|
| Caught | 66 |
| Missed, had error signals but score below threshold | 37 |
| Missed, no error signals | 7 |
| Missed, no readings before failure | 5 |

## Falsely flagged drives (97)

| Result | Drives |
|---|---|
| Had error signals, no failure seen | 83 |
| Failed, but flagged too early | 13 |
| No error signals, no failure seen | 1 |

## What this means

- A non-zero error count alone does not tell failing and surviving drives apart well.
- A lower threshold could catch some of the 37, at the cost of more false flags.
- "Error signals" means a non-zero value in SMART 5, 187, 188, 197 or 198.
- "No failure seen" means none in data up to 30 September 2026.
- These findings were not used to change the model.