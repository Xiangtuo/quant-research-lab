# Architecture

`quant-research-lab` keeps third-party quant engines behind thin adapters.
The project does not fork Qlib, RD-Agent, AlphaGen, vectorbt, or provider
libraries.

## Flow

```text
provider download -> normalized OHLCV -> Qlib artifacts
                                  -> factor store -> IC validation
                                  -> model/backtest/report adapters
```

## Engine Roles

- Qlib is the formal model training and portfolio backtest engine.
- RD-Agent is the Linux/Docker LLM research loop for factor/model
  co-optimization.
- AlphaGen can be added as a symbolic/RL factor engine after the first Qlib
  baseline is stable.
- vectorbt is for fast signal and parameter scans only.
- QuantStats writes portable HTML reports.

## Data Contract

All provider data is converted to this OHLCV schema before anything else uses
it:

```text
datetime,symbol,market,asset_type,open,high,low,close,volume,amount,adj_factor
```

This keeps data provenance and engine compatibility separate.
