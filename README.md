# quant-research-lab

An end-to-end quantitative research lab for data loading, factor mining,
model training, backtesting, and reporting.

The project is designed around a Linux-first WSL/Docker workflow:

- [Qlib](https://github.com/microsoft/qlib) is the primary data, model, and
  portfolio backtest engine.
- [RD-Agent](https://github.com/microsoft/RD-Agent) is the primary LLM-driven
  factor/model co-optimization loop.
- `yfinance`, `AKShare`, and `CCXT` are provider adapters for US equities,
  US ETFs, Hong Kong ETFs, A-shares, A-share ETFs, and crypto OHLCV data.
- `vectorbt` is an optional fast signal-scanning engine.
- `QuantStats` is an optional HTML report generator.

## Quick Start

```bash
cp .env.example .env
docker compose build
docker compose run --rm lab qrl --help
```

For full-market A-share/US non-Docker Linux research, see
[docs/linux_non_docker_full_market_workflow.md](docs/linux_non_docker_full_market_workflow.md).

Download a small research dataset:

```bash
docker compose run --rm lab qrl data download \
  --provider yfinance \
  --market us \
  --symbols AAPL,MSFT,NVDA \
  --start 2018-01-01
```

Download ETF datasets:

```bash
docker compose run --rm lab qrl data download \
  --provider yfinance \
  --market us \
  --asset-type etf \
  --symbols SPY,QQQ,IWM,TLT,GLD \
  --start 2018-01-01

docker compose run --rm lab qrl data download \
  --provider yfinance \
  --market hk \
  --asset-type etf \
  --symbols 2800,3033,3067,3110 \
  --start 2018-01-01

docker compose run --rm lab qrl data download \
  --provider akshare \
  --market cn \
  --asset-type etf \
  --symbols 510300,510500,159915,588000,512100 \
  --start 2018-01-01 \
  --adjust qfq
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

Generate and validate one LLM factor:

```bash
docker compose run --rm lab qrl factors mine \
  --engine llm \
  --market cn \
  --name etf_momentum_volatility \
  --prompt "Create an ETF rotation factor using 60-day momentum penalized by 20-day volatility."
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
