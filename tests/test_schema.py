from __future__ import annotations

import pandas as pd

from quant_research_lab.data.schema import OHLCV_COLUMNS, normalize_ohlcv


def test_normalize_ohlcv_adds_required_metadata() -> None:
    raw = pd.DataFrame(
        {
            "datetime": ["2024-01-02", "2024-01-03"],
            "open": [10.0, 11.0],
            "high": [11.0, 12.0],
            "low": [9.0, 10.5],
            "close": [10.5, 11.5],
            "volume": [1000, 1200],
        }
    )

    out = normalize_ohlcv(raw, symbol="AAPL", market="us", asset_type="equity")

    assert list(out.columns) == OHLCV_COLUMNS
    assert out["symbol"].unique().tolist() == ["AAPL"]
    assert out["amount"].tolist() == [10500.0, 13800.0]
    assert out["adj_factor"].tolist() == [1.0, 1.0]
