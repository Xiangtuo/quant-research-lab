from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LabPaths:
    root: Path
    data: Path
    raw: Path
    normalized: Path
    qlib_bin: Path
    features: Path
    reports: Path

    @classmethod
    def from_env(cls, root: Path | None = None) -> "LabPaths":
        project_root = root or Path.cwd()
        data_dir = Path(os.getenv("QRL_DATA_DIR", "data"))
        report_dir = Path(os.getenv("QRL_REPORT_DIR", "reports"))
        if not data_dir.is_absolute():
            data_dir = project_root / data_dir
        if not report_dir.is_absolute():
            report_dir = project_root / report_dir
        return cls(
            root=project_root,
            data=data_dir,
            raw=data_dir / "raw",
            normalized=data_dir / "normalized",
            qlib_bin=data_dir / "qlib_bin",
            features=data_dir / "features",
            reports=report_dir,
        )

    def ensure(self) -> None:
        for path in (self.raw, self.normalized, self.qlib_bin, self.features, self.reports):
            path.mkdir(parents=True, exist_ok=True)
