from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd


OHLCV_COLUMNS = [
    "datetime",
    "symbol",
    "market",
    "asset_type",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "amount",
    "adj_factor",
]


def normalize_ohlcv(
    frame: pd.DataFrame,
    *,
    symbol: str,
    market: str,
    asset_type: str,
    column_map: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Return a strict OHLCV dataframe used by every downstream adapter."""
    data = frame.rename(columns=column_map or {}).copy()
    if "datetime" not in data.columns:
        if isinstance(data.index, pd.DatetimeIndex):
            data = data.reset_index().rename(columns={data.index.name or "index": "datetime"})
        elif "date" in data.columns:
            data = data.rename(columns={"date": "datetime"})
        else:
            raise ValueError("input data must include datetime/date or use a DatetimeIndex")

    for required in ("open", "high", "low", "close", "volume"):
        if required not in data.columns:
            raise ValueError(f"missing required OHLCV column: {required}")

    data["datetime"] = pd.to_datetime(data["datetime"]).dt.tz_localize(None)
    data["symbol"] = symbol
    data["market"] = market
    data["asset_type"] = asset_type
    data["amount"] = data["amount"] if "amount" in data.columns else data["close"] * data["volume"]
    data["adj_factor"] = data["adj_factor"] if "adj_factor" in data.columns else 1.0

    data = data[OHLCV_COLUMNS]
    numeric_columns = ["open", "high", "low", "close", "volume", "amount", "adj_factor"]
    data[numeric_columns] = data[numeric_columns].replace([np.inf, -np.inf], np.nan)
    data = data.dropna(subset=["datetime", "symbol", "open", "high", "low", "close"])
    data = data.drop_duplicates(["datetime", "symbol"]).sort_values(["symbol", "datetime"])
    return data.reset_index(drop=True)


def require_columns(frame: pd.DataFrame, columns: Iterable[str]) -> None:
    missing = [column for column in columns if column not in frame.columns]
    if missing:
        raise ValueError(f"missing columns: {', '.join(missing)}")
