from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class FactorRecord:
    name: str
    source: str
    market: str
    horizon: int
    rows: int
    coverage: float
    mean_ic: float | None
    rank_ic: float | None
    code_hash: str
    created_at: str


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def append_factor_record(path: Path, record: FactorRecord) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(asdict(record), sort_keys=True) + "\n")


def make_record(
    *,
    name: str,
    source: str,
    market: str,
    horizon: int,
    rows: int,
    coverage: float,
    mean_ic: float | None,
    rank_ic: float | None,
    code: str,
) -> FactorRecord:
    return FactorRecord(
        name=name,
        source=source,
        market=market,
        horizon=horizon,
        rows=rows,
        coverage=coverage,
        mean_ic=mean_ic,
        rank_ic=rank_ic,
        code_hash=hash_text(code),
        created_at=datetime.now(timezone.utc).isoformat(),
    )
