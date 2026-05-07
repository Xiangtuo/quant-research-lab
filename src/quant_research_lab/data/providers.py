from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

import pandas as pd

from quant_research_lab.data.schema import normalize_ohlcv


class Provider(Protocol):
    name: str

    def download(self, symbols: list[str], start: str, end: str | None = None) -> pd.DataFrame:
        ...


@dataclass
class DownloadRequest:
    provider: str
    market: str
    asset_type: str
    symbols: list[str]
    start: str
    end: str | None = None
    interval: str = "1d"
    exchange: str = "binance"


class YFinanceProvider:
    name = "yfinance"

    def __init__(self, market: str, asset_type: str, interval: str = "1d") -> None:
        self.market = market
        self.asset_type = asset_type
        self.interval = interval

    def download(self, symbols: list[str], start: str, end: str | None = None) -> pd.DataFrame:
        import yfinance as yf

        frames: list[pd.DataFrame] = []
        for symbol in symbols:
            raw = yf.download(symbol, start=start, end=end, interval=self.interval, auto_adjust=False, progress=False)
            if raw.empty:
                continue
            if isinstance(raw.columns, pd.MultiIndex):
                raw.columns = raw.columns.get_level_values(0)
            raw.columns = [str(col).lower().replace(" ", "_") for col in raw.columns]
            if "adj_close" in raw.columns:
                raw["adj_factor"] = raw["adj_close"] / raw["close"]
            frames.append(normalize_ohlcv(raw, symbol=symbol, market=self.market, asset_type=self.asset_type))
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


class AKShareProvider:
    name = "akshare"

    def __init__(self, market: str, asset_type: str, interval: str = "1d") -> None:
        self.market = market
        self.asset_type = asset_type
        self.interval = interval

    def download(self, symbols: list[str], start: str, end: str | None = None) -> pd.DataFrame:
        import akshare as ak

        frames: list[pd.DataFrame] = []
        start_date = start.replace("-", "")
        end_date = (end or datetime.now(timezone.utc).date().isoformat()).replace("-", "")
        for symbol in symbols:
            raw = ak.stock_zh_a_hist(symbol=symbol, period="daily", start_date=start_date, end_date=end_date, adjust="qfq")
            if raw.empty:
                continue
            column_map = {
                "日期": "datetime",
                "开盘": "open",
                "最高": "high",
                "最低": "low",
                "收盘": "close",
                "成交量": "volume",
                "成交额": "amount",
            }
            frames.append(
                normalize_ohlcv(
                    raw,
                    symbol=symbol,
                    market=self.market,
                    asset_type=self.asset_type,
                    column_map=column_map,
                )
            )
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


class CCXTProvider:
    name = "ccxt"

    def __init__(self, market: str, asset_type: str, exchange: str = "binance", interval: str = "1d") -> None:
        self.market = market
        self.asset_type = asset_type
        self.exchange = exchange
        self.interval = interval

    def download(self, symbols: list[str], start: str, end: str | None = None) -> pd.DataFrame:
        import ccxt

        exchange_cls = getattr(ccxt, self.exchange)
        client = exchange_cls({"enableRateLimit": True})
        since = client.parse8601(f"{start}T00:00:00Z")
        end_ms = client.parse8601(f"{end}T00:00:00Z") if end else client.milliseconds()
        frames: list[pd.DataFrame] = []
        for symbol in symbols:
            rows = []
            cursor = since
            while cursor and cursor < end_ms:
                batch = client.fetch_ohlcv(symbol, timeframe=self.interval, since=cursor, limit=1000)
                if not batch:
                    break
                rows.extend(batch)
                next_cursor = batch[-1][0] + 1
                if next_cursor <= cursor:
                    break
                cursor = next_cursor
                if hasattr(client, "sleep"):
                    client.sleep(client.rateLimit)
            raw = pd.DataFrame(rows, columns=["datetime", "open", "high", "low", "close", "volume"])
            if raw.empty:
                continue
            raw["datetime"] = pd.to_datetime(raw["datetime"], unit="ms")
            frames.append(normalize_ohlcv(raw, symbol=symbol, market=self.market, asset_type=self.asset_type))
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def make_provider(request: DownloadRequest) -> Provider:
    provider = request.provider.lower()
    if provider == "yfinance":
        return YFinanceProvider(request.market, request.asset_type, request.interval)
    if provider == "akshare":
        return AKShareProvider(request.market, request.asset_type, request.interval)
    if provider == "ccxt":
        return CCXTProvider(request.market, request.asset_type, request.exchange, request.interval)
    raise ValueError(f"unsupported provider: {request.provider}")


def write_raw_snapshot(frame: pd.DataFrame, root: Path, request: DownloadRequest) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = root / request.provider / request.market / f"ohlcv_{stamp}.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path, index=False)
    return path
