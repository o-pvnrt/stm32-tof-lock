# Gesture Datasets

Time-of-Flight hand gesture trajectories collected during the **ST / Grenoble INP – Phelma Hackathon** using the `VL53L5CX` 8×8 sensor (`40–350 mm` range, `15 Hz`) and [`tools/template_logger_gui.py`](../tools/template_logger_gui.py).

## Signal Format

Each row in every CSV file is a single segmented gesture containing **128 comma-separated floats** (`0..100`), representing **32 linearly resampled timestamps × 4 interleaved axes**:

```text
x0, y0, d0, s0, x1, y1, d1, s1, ..., x31, y31, d31, s31
```

- `x`, `y` — hand centroid across the 8×8 grid, scaled to `0..100`
- `d` — mean hand distance relative to `TOF_MAX_MM` (`350 mm`), scaled to `0..100`
- `s` — hand surface area (number of active zones out of 64), scaled to `0..100`

## Classes Recorded

We recorded **11 gesture classes** during data exploration (`data/*.csv` for training, `data/test/*.csv` for holdout validation) and selected the **4 most distinct classes** for the final deployed model in [`model/`](../model/).

| Class | Train (`data/`) | Test (`data/test/`) | Used in Final Model |
|---|---:|---:|:---:|
| `PUSH` | 90 | 20 | **Yes** |
| `DOWN` | 90 | 20 | **Yes** |
| `DIAGONAL_DOWN_RIGHT` | 90 | 20 | **Yes** |
| `DIAGONAL_DOWN_LEFT` | 90 | 20 | **Yes** |
| `UP` | 90 | 20 | No (exploratory) |
| `LEFT` | 90 | 20 | No (exploratory) |
| `RIGHT` | 90 | 20 | No (exploratory) |
| `DIAGONAL_UPPER_LEFT` | 90 | 20 | No (exploratory) |
| `DIAGONAL_UPPER_RIGHT` | 90 | 23 | No (exploratory) |
| `CIRCLE_TO_THE_LEFT` | 90 | 20 | No (exploratory) |
| `CIRCLE_TO_THE_RIGHT` | 90 | 20 | No (exploratory) |
