from __future__ import annotations

import subprocess
import os
from pathlib import Path


def run_rdagent_fin_quant(env_file: Path | None = None) -> int:
    env = os.environ.copy()
    if env_file and env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            env[key.strip()] = value.strip()
    command = ["rdagent", "fin_quant"]
    return subprocess.call(command, env=env)


def generate_llm_factor_template(name: str) -> str:
    safe_name = name.lower().replace("-", "_").replace(" ", "_")
    return f'''from __future__ import annotations

import pandas as pd


def {safe_name}(prices: pd.DataFrame) -> pd.Series:
    """Example generated factor: 20-day momentum minus 20-day volatility."""
    close = prices.groupby("symbol")["close"]
    returns = close.pct_change()
    momentum = close.pct_change(20)
    volatility = returns.groupby(prices["symbol"]).rolling(20).std().reset_index(level=0, drop=True)
    return momentum - volatility
'''
