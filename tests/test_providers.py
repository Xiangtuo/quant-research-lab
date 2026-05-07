from __future__ import annotations

from quant_research_lab.data.providers import akshare_period, normalize_yfinance_symbol


def test_hk_yfinance_symbol_adds_suffix_and_padding() -> None:
    assert normalize_yfinance_symbol("2800", "hk") == "2800.HK"
    assert normalize_yfinance_symbol("5", "hk") == "0005.HK"
    assert normalize_yfinance_symbol("2800.HK", "hk") == "2800.HK"


def test_akshare_period_aliases() -> None:
    assert akshare_period("1d") == "daily"
    assert akshare_period("1wk") == "weekly"
    assert akshare_period("1mo") == "monthly"
