from __future__ import annotations

import numpy as np
import pandas as pd


def build_factor_set(prices: pd.DataFrame, factor_set: str) -> pd.DataFrame:
    factor_set = factor_set.lower()
    if factor_set in {"ta", "baseline"}:
        return _technical_factors(prices)
    if factor_set in {"alpha158", "alpha360"}:
        return _qlib_placeholder_factors(prices, factor_set)
    raise ValueError(f"unsupported factor set: {factor_set}")


def _technical_factors(prices: pd.DataFrame) -> pd.DataFrame:
    data = prices.sort_values(["symbol", "datetime"]).copy()
    group = data.groupby("symbol", group_keys=False)
    data["return_1d"] = group["close"].pct_change()
    data["return_5d"] = group["close"].pct_change(5)
    data["momentum_20d"] = group["close"].pct_change(20)
    data["volatility_20d"] = group["return_1d"].rolling(20).std().reset_index(level=0, drop=True)
    data["volume_z_20d"] = group["volume"].transform(lambda s: (s - s.rolling(20).mean()) / s.rolling(20).std())
    data["close_to_ma20"] = group["close"].transform(lambda s: s / s.rolling(20).mean() - 1.0)
    factor_cols = ["return_1d", "return_5d", "momentum_20d", "volatility_20d", "volume_z_20d", "close_to_ma20"]
    return _clean_factor_frame(data, factor_cols)


def _qlib_placeholder_factors(prices: pd.DataFrame, factor_set: str) -> pd.DataFrame:
    data = _technical_factors(prices)
    data["factor_family"] = factor_set
    return data


def _clean_factor_frame(data: pd.DataFrame, factor_cols: list[str]) -> pd.DataFrame:
    out = data[["datetime", "symbol", "market", *factor_cols]].copy()
    out[factor_cols] = out[factor_cols].replace([np.inf, -np.inf], np.nan)
    return out.dropna(how="all", subset=factor_cols).reset_index(drop=True)
