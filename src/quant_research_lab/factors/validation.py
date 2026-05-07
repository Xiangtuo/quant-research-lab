from __future__ import annotations

import pandas as pd


def forward_returns(prices: pd.DataFrame, horizon: int = 5) -> pd.DataFrame:
    data = prices.sort_values(["symbol", "datetime"]).copy()
    data["forward_return"] = data.groupby("symbol")["close"].shift(-horizon) / data["close"] - 1.0
    return data[["datetime", "symbol", "forward_return"]]


def factor_ic(factors: pd.DataFrame, prices: pd.DataFrame, *, horizon: int = 5) -> pd.DataFrame:
    target = forward_returns(prices, horizon=horizon)
    merged = factors.merge(target, on=["datetime", "symbol"], how="inner")
    factor_cols = [
        col
        for col in merged.columns
        if col not in {"datetime", "symbol", "market", "forward_return", "factor_family"}
    ]
    rows: list[dict[str, object]] = []
    for factor in factor_cols:
        valid = merged[[factor, "forward_return"]].dropna()
        if len(valid) < 5:
            rows.append({"factor": factor, "rows": len(valid), "coverage": 0.0, "mean_ic": None, "rank_ic": None})
            continue
        rows.append(
            {
                "factor": factor,
                "rows": len(valid),
                "coverage": len(valid) / max(len(merged), 1),
                "mean_ic": valid[factor].corr(valid["forward_return"], method="pearson"),
                "rank_ic": valid[factor].corr(valid["forward_return"], method="spearman"),
            }
        )
    return pd.DataFrame(rows)
