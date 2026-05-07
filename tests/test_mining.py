from __future__ import annotations

import pandas as pd

import pytest

from quant_research_lab.factors.mining import (
    factor_function_name,
    generate_llm_factor_template,
    run_rdagent_fin_quant,
    run_single_factor_code,
)


def test_factor_function_name_is_valid_identifier() -> None:
    assert factor_function_name("60d momentum-vol") == "factor_60d_momentum_vol"


def test_run_single_factor_code_executes_generated_factor() -> None:
    prices = pd.DataFrame(
        {
            "datetime": pd.date_range("2024-01-01", periods=30),
            "symbol": ["SPY"] * 30,
            "market": ["us"] * 30,
            "close": range(100, 130),
        }
    )
    code = generate_llm_factor_template("demo_factor")

    out = run_single_factor_code(code, prices, "demo_factor")

    assert list(out.columns) == ["datetime", "symbol", "market", "demo_factor"]
    assert len(out) == len(prices)


def test_rdagent_missing_executable_has_helpful_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _: None)
    with pytest.raises(RuntimeError, match="rdagent executable not found"):
        run_rdagent_fin_quant()
