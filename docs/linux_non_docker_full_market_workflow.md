# Non-Docker Linux Full-Market Workflow

This guide is for a plain Linux host, not Docker. It covers full A-share and
US equity/ETF downloads, factor development, and multi-factor backtesting.

The examples assume the project branch is already checked out:

```bash
git clone https://github.com/Xiangtuo/quant-research-lab.git
cd quant-research-lab
git checkout codex/bootstrap-quant-research-lab
```

## 1. Environment

Use Python 3.10 because Qlib and RD-Agent are most stable on the 3.10/3.11
line, and RD-Agent is Linux-first.

```bash
sudo apt-get update
sudo apt-get install -y python3.10 python3.10-venv python3.10-dev build-essential git curl

python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip setuptools wheel
pip install -e ".[data,research,qlib,llm,dev]"
```

Optional RD-Agent:

```bash
pip install -e ".[rdagent]"
```

Configure LLM access only when you want LLM factor generation or RD-Agent:

```bash
cp .env.example .env
export OPENAI_API_KEY="your_key"
export CHAT_MODEL="gpt-4o"
```

Smoke test:

```bash
qrl --help
python -m compileall src tests
python -m pytest
```

## 2. Universe Files

Create a local universe directory. These files are not committed because they
change over time.

```bash
mkdir -p data/universe/chunks
mkdir -p runs
```

### A-Share Stocks And ETFs

A-share stocks use AKShare `stock_info_a_code_name`. A-share ETFs use AKShare
`fund_etf_spot_em`, then historical data is downloaded with `fund_etf_hist_em`.

```bash
python - <<'PY'
from pathlib import Path
import akshare as ak

out = Path("data/universe")
out.mkdir(parents=True, exist_ok=True)

stocks = ak.stock_info_a_code_name()
stock_col = "code" if "code" in stocks.columns else stocks.columns[0]
stocks[stock_col].astype(str).str.zfill(6).drop_duplicates().sort_values().to_csv(
    out / "cn_a_stock_symbols.txt", index=False, header=False
)

etfs = ak.fund_etf_spot_em()
code_col = "代码" if "代码" in etfs.columns else etfs.columns[0]
etfs[code_col].astype(str).str.zfill(6).drop_duplicates().sort_values().to_csv(
    out / "cn_etf_symbols.txt", index=False, header=False
)
PY
```

### US Stocks And ETFs

Use Nasdaq Trader symbol directory files. Nasdaq states these files are updated
throughout the day. Combine `nasdaqlisted.txt` and `otherlisted.txt`; both files
include an ETF flag. Yahoo Finance uses `BRK-B` style tickers, so convert dots
to hyphens before using `yfinance`.

```bash
python - <<'PY'
from io import StringIO
from pathlib import Path
import pandas as pd
import requests

out = Path("data/universe")
out.mkdir(parents=True, exist_ok=True)

urls = [
    "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt",
    "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt",
]

frames = []
for url in urls:
    text = requests.get(url, timeout=30).text
    lines = [line for line in text.splitlines() if line and not line.startswith("File Creation Time")]
    frames.append(pd.read_csv(StringIO("\n".join(lines)), sep="|"))

data = pd.concat(frames, ignore_index=True)
symbol_col = "Symbol" if "Symbol" in data.columns else "ACT Symbol"
test_col = "Test Issue" if "Test Issue" in data.columns else None

if test_col:
    data = data[data[test_col].fillna("N").eq("N")]

data["yf_symbol"] = data[symbol_col].astype(str).str.replace(".", "-", regex=False)
data = data[~data["yf_symbol"].str.contains(r"[$^/]", regex=True, na=False)]

etf_flag = data["ETF"].fillna("N").astype(str).str.upper().eq("Y")
data.loc[~etf_flag, "yf_symbol"].drop_duplicates().sort_values().to_csv(
    out / "us_stock_symbols.txt", index=False, header=False
)
data.loc[etf_flag, "yf_symbol"].drop_duplicates().sort_values().to_csv(
    out / "us_etf_symbols.txt", index=False, header=False
)
PY
```

### Split Into Download Batches

Full-market downloads are network-heavy. Use batches of 50 symbols to reduce
URL length and make retries simple.

```bash
python - <<'PY'
from pathlib import Path

universe = Path("data/universe")
chunks = universe / "chunks"
chunks.mkdir(parents=True, exist_ok=True)

for file in ["cn_a_stock_symbols.txt", "cn_etf_symbols.txt", "us_stock_symbols.txt", "us_etf_symbols.txt"]:
    symbols = [line.strip() for line in (universe / file).read_text().splitlines() if line.strip()]
    prefix = file.replace("_symbols.txt", "")
    for i in range(0, len(symbols), 50):
        (chunks / f"{prefix}_{i // 50:04d}.txt").write_text(",".join(symbols[i:i+50]) + "\n")
PY
```

## 3. Download Full History

Set a conservative start date. For A-shares, 2005 is usually enough for most
modern ETF and stock research. For US data, 1990 works for many long-lived
symbols, but not every ticker has data from that date.

```bash
export START_CN=2005-01-01
export START_US=1990-01-01
```

### A-Share Stocks

```bash
for f in data/universe/chunks/cn_a_stock_*.txt; do
  symbols="$(cat "$f")"
  echo "Downloading $f"
  qrl data download \
    --provider akshare \
    --market cn \
    --asset-type equity \
    --symbols "$symbols" \
    --start "$START_CN" \
    --adjust qfq || echo "FAILED $f" >> runs/download_failures.log
done
```

### A-Share ETFs

```bash
for f in data/universe/chunks/cn_etf_*.txt; do
  symbols="$(cat "$f")"
  echo "Downloading $f"
  qrl data download \
    --provider akshare \
    --market cn \
    --asset-type etf \
    --symbols "$symbols" \
    --start "$START_CN" \
    --adjust qfq || echo "FAILED $f" >> runs/download_failures.log
done
```

### US Stocks

```bash
for f in data/universe/chunks/us_stock_*.txt; do
  symbols="$(cat "$f")"
  echo "Downloading $f"
  qrl data download \
    --provider yfinance \
    --market us \
    --asset-type equity \
    --symbols "$symbols" \
    --start "$START_US" || echo "FAILED $f" >> runs/download_failures.log
done
```

### US ETFs

```bash
for f in data/universe/chunks/us_etf_*.txt; do
  symbols="$(cat "$f")"
  echo "Downloading $f"
  qrl data download \
    --provider yfinance \
    --market us \
    --asset-type etf \
    --symbols "$symbols" \
    --start "$START_US" || echo "FAILED $f" >> runs/download_failures.log
done
```

Retry failures after the first pass:

```bash
cat runs/download_failures.log
```

## 4. Build Qlib Artifacts

The project stores a normalized parquet first, then emits Qlib-friendly
calendar, instrument, and per-symbol feature files.

```bash
qrl data build-qlib --market cn
qrl data build-qlib --market us
```

Expected layout:

```text
data/normalized/cn/ohlcv.parquet
data/normalized/us/ohlcv.parquet
data/qlib_bin/cn/calendars/day.txt
data/qlib_bin/cn/instruments/all.txt
data/qlib_bin/cn/features/*.csv
data/qlib_bin/us/calendars/day.txt
data/qlib_bin/us/instruments/all.txt
data/qlib_bin/us/features/*.csv
```

## 5. Build Baseline Factors

Start with deterministic technical factors before using LLM/RD-Agent.

```bash
qrl factors build --market cn --set ta --horizon 5
qrl factors build --market us --set ta --horizon 5
```

Outputs:

```text
data/features/cn/ta.parquet
data/features/cn/ta_ic.csv
data/features/us/ta.parquet
data/features/us/ta_ic.csv
data/features/registry.jsonl
```

Initial factor set:

```text
return_1d
return_5d
momentum_20d
volatility_20d
volume_z_20d
close_to_ma20
```

## 6. LLM Factor Development

A single LLM factor can be generated, executed against normalized data,
validated with IC, and registered.

```bash
qrl factors mine \
  --engine llm \
  --market cn \
  --name cn_etf_momentum_vol_penalty \
  --horizon 5 \
  --prompt "Create a cross-sectional ETF rotation factor using only past data: 60-day momentum minus 20-day volatility penalty and 20-day volume confirmation."
```

US example:

```bash
qrl factors mine \
  --engine llm \
  --market us \
  --name us_equity_quality_momentum_proxy \
  --horizon 10 \
  --prompt "Create a past-data-only factor for US equities combining 60-day momentum, 20-day volatility penalty, and abnormal volume confirmation."
```

Important constraints for prompts:

- Use only current and past rows within each symbol.
- Return one `pd.Series` aligned to the input price rows.
- Do not use future returns, benchmark future returns, or target labels.
- Do not read files or call APIs inside generated factor code.

## 7. RD-Agent Factor/Model Mining

RD-Agent is optional and heavier. Use it after the baseline factor and backtest
loop is stable.

```bash
export OPENAI_API_KEY="your_key"
export CHAT_MODEL="gpt-4o"
qrl factors mine --engine rdagent --config configs/rdagent/fin_quant.env
```

If the command says `rdagent executable not found`, install the optional extra:

```bash
pip install -e ".[rdagent]"
```

## 8. Multi-Factor Research Template

The current CLI writes factor parquet and IC reports. For a transparent
multi-factor research loop, use a small Python research script first; promote
the logic into a reusable strategy module after it survives validation.

Create `research/multifactor_rank_backtest.py`:

```bash
mkdir -p research
cat > research/multifactor_rank_backtest.py <<'PY'
from pathlib import Path
import pandas as pd

MARKET = "cn"          # cn or us
HOLD_N = 10            # use 2-5 for ETF rotation, 10-50 for stock baskets
REBALANCE = "W-FRI"    # weekly Friday rebalance
COST_BPS = 10          # one-way cost estimate

root = Path("data")
prices = pd.read_parquet(root / "normalized" / MARKET / "ohlcv.parquet")
factors = pd.read_parquet(root / "features" / MARKET / "ta.parquet")

data = prices.merge(factors, on=["datetime", "symbol", "market"], how="inner")
data = data.sort_values(["datetime", "symbol"])
data["ret_1d_fwd"] = data.groupby("symbol")["close"].shift(-1) / data["close"] - 1.0

factor_cols = [
    "return_5d",
    "momentum_20d",
    "close_to_ma20",
    "volume_z_20d",
    "volatility_20d",
]

for col in factor_cols:
    high_value_is_good = col not in {"volatility_20d"}
    data[f"{col}_rank"] = data.groupby("datetime")[col].rank(pct=True, ascending=high_value_is_good)

data["score"] = (
    0.25 * data["return_5d_rank"]
    + 0.30 * data["momentum_20d_rank"]
    + 0.20 * data["close_to_ma20_rank"]
    + 0.15 * data["volume_z_20d_rank"]
    + 0.10 * data["volatility_20d_rank"]
)

calendar = pd.DataFrame({"datetime": sorted(data["datetime"].unique())})
rebalance_dates = set(
    calendar.set_index("datetime").resample(REBALANCE).last().dropna().index
)

positions = []
last_holding = set()
cost = COST_BPS / 10000.0

for dt, day in data.groupby("datetime", sort=True):
    if dt in rebalance_dates:
        chosen = day.dropna(subset=["score"]).nlargest(HOLD_N, "score")["symbol"].tolist()
        holding = set(chosen)
        turnover = len(holding.symmetric_difference(last_holding)) / max(HOLD_N, 1)
        last_holding = holding
    if not last_holding:
        continue
    held = day[day["symbol"].isin(last_holding)].copy()
    if held.empty:
        continue
    daily_ret = held["ret_1d_fwd"].mean()
    daily_cost = cost * turnover if dt in rebalance_dates else 0.0
    positions.append({"datetime": dt, "return": daily_ret - daily_cost, "holding_count": len(last_holding)})

result = pd.DataFrame(positions).dropna()
result["equity"] = (1.0 + result["return"]).cumprod()

ann = 252
total_return = result["equity"].iloc[-1] - 1.0
sharpe = result["return"].mean() / result["return"].std() * (ann ** 0.5)
max_drawdown = (result["equity"] / result["equity"].cummax() - 1.0).min()

Path("reports").mkdir(exist_ok=True)
result.to_csv(f"reports/{MARKET}_multifactor_rank_backtest.csv", index=False)
print({
    "market": MARKET,
    "rows": len(result),
    "total_return": round(float(total_return), 4),
    "sharpe": round(float(sharpe), 4),
    "max_drawdown": round(float(max_drawdown), 4),
})
PY
```

Run it:

```bash
python research/multifactor_rank_backtest.py
```

For ETF rotation, set:

```python
MARKET = "cn"
HOLD_N = 2
```

For US broad equity baskets, set:

```python
MARKET = "us"
HOLD_N = 25
```

## 9. Qlib Training And Backtest

After factor IC and the simple rank backtest look reasonable, use Qlib for a
formal model/backtest run.

```bash
qrl model train --engine qlib --config configs/qlib/lightgbm_alpha158.yaml
qrl backtest --engine qlib --config configs/qlib/lightgbm_alpha158.yaml
```

For production research, create separate configs:

```text
configs/qlib/cn_a_share_multifactor.yaml
configs/qlib/cn_etf_rotation.yaml
configs/qlib/us_equity_multifactor.yaml
configs/qlib/us_etf_rotation.yaml
```

Use the simple Python backtest to debug factor direction, rebalance frequency,
transaction costs, and universe filters before moving logic into Qlib.

## 10. Practical Checks

Full-market free data has rough edges. Always run these checks before trusting
results:

- Count symbols and rows after each batch.
- Check duplicate `(datetime, symbol)` rows.
- Check adjusted price continuity around splits/dividends.
- Split stock and ETF universes; do not compare ETF liquidity with stock
  liquidity without normalization.
- Exclude symbols with too little history for long-horizon factors.
- Use out-of-sample periods and walk-forward validation.
- Add realistic costs: A-share stamp duty, commission, slippage, US spread and
  commission assumptions.
- Treat very high Sharpe from free EOD data as suspicious until it survives
  delay, cost, missing-data, and top-trade-removal tests.

## 11. Data Source Notes

- A-share stocks: AKShare `stock_zh_a_hist`.
- A-share ETFs: AKShare `fund_etf_hist_em`.
- US stocks and ETFs: Nasdaq Trader symbol directory for the universe,
  `yfinance` for historical OHLCV.
- Nasdaq Trader symbol directory files are updated throughout the trading day.
- Free provider data is suitable for research prototyping, not final
  institutional-grade point-in-time production research.
