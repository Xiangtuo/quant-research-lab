from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def write_json_report(path: Path, payload: dict[str, object]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return path


def write_quantstats_report(returns: pd.Series, output: Path, benchmark: pd.Series | None = None) -> Path:
    import quantstats as qs

    output.parent.mkdir(parents=True, exist_ok=True)
    qs.reports.html(returns, benchmark=benchmark, output=str(output))
    return output
