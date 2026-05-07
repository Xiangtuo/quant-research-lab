from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass(frozen=True)
class QlibExportResult:
    market: str
    output_dir: Path
    calendar_path: Path
    instruments_path: Path
    feature_dir: Path
    rows: int
    symbols: int


def export_qlib_artifacts(frame: pd.DataFrame, output_dir: Path, market: str) -> QlibExportResult:
    """Prepare Qlib-friendly CSV artifacts from normalized OHLCV data.

    Qlib's binary dump step can be run later with pyqlib installed. Keeping this
    intermediate format explicit makes provider bugs easier to inspect.
    """
    market_dir = output_dir / market
    feature_dir = market_dir / "features"
    feature_dir.mkdir(parents=True, exist_ok=True)

    clean = frame.copy()
    clean["datetime"] = pd.to_datetime(clean["datetime"]).dt.strftime("%Y-%m-%d")

    calendar = sorted(clean["datetime"].unique())
    calendar_path = market_dir / "calendars" / "day.txt"
    calendar_path.parent.mkdir(parents=True, exist_ok=True)
    calendar_path.write_text("\n".join(calendar) + "\n", encoding="utf-8")

    instruments_path = market_dir / "instruments" / "all.txt"
    instruments_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for symbol, group in clean.groupby("symbol"):
        lines.append(f"{symbol}\t{group['datetime'].min()}\t{group['datetime'].max()}")
        out = group[["datetime", "open", "high", "low", "close", "volume", "amount", "adj_factor"]]
        out.to_csv(feature_dir / f"{symbol.replace('/', '_')}.csv", index=False)
    instruments_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return QlibExportResult(
        market=market,
        output_dir=market_dir,
        calendar_path=calendar_path,
        instruments_path=instruments_path,
        feature_dir=feature_dir,
        rows=len(clean),
        symbols=clean["symbol"].nunique(),
    )
