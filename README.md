# quant-research-lab

An end-to-end quantitative research lab for data loading, factor mining,
model training, backtesting, and reporting.

The project is designed around a Linux-first WSL/Docker workflow:

- [Qlib](https://github.com/microsoft/qlib) is the primary data, model, and
  portfolio backtest engine.
- [RD-Agent](https://github.com/microsoft/RD-Agent) is the primary LLM-driven
  factor/model co-optimization loop.
- `yfinance`, `AKShare`, and `CCXT` are provider adapters for US equities,
  A-shares, and crypto OHLCV data.
- `vectorbt` is an optional fast signal-scanning engine.
- `QuantStats` is an optional HTML report generator.

## Quick Start

```bash
cp .env.example .env
docker compose build
docker compose run --rm lab qrl --help
```

Download a small research dataset:

```bash
docker compose run --rm lab qrl data download \
  --provider yfinance \
  --market us \
  --symbols AAPL,MSFT,NVDA \
  --start 2018-01-01
```

Prepare Qlib input artifacts:

```bash
docker compose run --rm lab qrl data build-qlib --market us
```

Run lightweight factor validation:

```bash
docker compose run --rm lab qrl factors build --market us --set ta
```

Run RD-Agent's finance quant scenario inside Linux/Docker:

```bash
docker compose run --rm lab qrl factors mine --engine rdagent
```

Train and backtest through Qlib:

```bash
docker compose run --rm lab qrl model train --engine qlib \
  --config configs/qlib/lightgbm_alpha158.yaml
docker compose run --rm lab qrl backtest --engine qlib \
  --config configs/qlib/lightgbm_alpha158.yaml
```

Generate a report inventory:

```bash
docker compose run --rm lab qrl report
```

## Data Layout

```text
data/
  raw/          provider-native snapshots
  normalized/   unified OHLCV parquet files
  qlib_bin/     generated Qlib-ready artifacts
  features/     mined or hand-written factor values
reports/        backtest and factor reports
```

Normalized OHLCV schema:

```text
datetime,symbol,market,asset_type,open,high,low,close,volume,amount,adj_factor
```

## Status

This repository starts with a minimal, runnable integration scaffold. The goal
is to keep vendor projects untouched and add thin adapters around them, so the
lab can evolve without forking Qlib, RD-Agent, AlphaGen, vectorbt, or provider
libraries.
