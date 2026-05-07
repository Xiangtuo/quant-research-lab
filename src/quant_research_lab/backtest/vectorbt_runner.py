from __future__ import annotations

import pandas as pd


def build_momentum_signal(prices: pd.DataFrame, lookback: int = 20) -> pd.DataFrame:
    data = prices.sort_values(["symbol", "datetime"]).copy()
    data["momentum"] = data.groupby("symbol")["close"].pct_change(lookback)
    data["entry"] = data["momentum"] > 0
    data["exit"] = data["momentum"] <= 0
    return data[["datetime", "symbol", "entry", "exit"]]


def run_vectorbt_signal_scan(prices: pd.DataFrame, signal: pd.DataFrame) -> dict[str, object]:
    import vectorbt as vbt

    wide_close = prices.pivot(index="datetime", columns="symbol", values="close")
    entries = signal.pivot(index="datetime", columns="symbol", values="entry").reindex_like(wide_close).fillna(False)
    exits = signal.pivot(index="datetime", columns="symbol", values="exit").reindex_like(wide_close).fillna(False)
    portfolio = vbt.Portfolio.from_signals(wide_close, entries, exits, freq="1D")
    return {
        "total_return": float(portfolio.total_return().mean()),
        "sharpe": float(portfolio.sharpe_ratio().mean()),
        "max_drawdown": float(portfolio.max_drawdown().mean()),
    }
