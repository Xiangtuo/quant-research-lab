from __future__ import annotations

from pathlib import Path

import pandas as pd

from quant_research_lab.data.schema import OHLCV_COLUMNS, require_columns


def normalized_path(root: Path, market: str) -> Path:
    return root / market / "ohlcv.parquet"


def append_normalized(frame: pd.DataFrame, root: Path, market: str) -> Path:
    require_columns(frame, OHLCV_COLUMNS)
    path = normalized_path(root, market)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        previous = pd.read_parquet(path)
        frame = pd.concat([previous, frame], ignore_index=True)
    frame = frame.drop_duplicates(["datetime", "symbol"]).sort_values(["symbol", "datetime"])
    frame.to_parquet(path, index=False)
    return path


def load_normalized(root: Path, market: str) -> pd.DataFrame:
    path = normalized_path(root, market)
    if not path.exists():
        raise FileNotFoundError(f"normalized dataset not found: {path}")
    frame = pd.read_parquet(path)
    require_columns(frame, OHLCV_COLUMNS)
    frame["datetime"] = pd.to_datetime(frame["datetime"])
    return frame.sort_values(["symbol", "datetime"]).reset_index(drop=True)
