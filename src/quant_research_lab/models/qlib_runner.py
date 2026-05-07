from __future__ import annotations

import subprocess
from pathlib import Path


def run_qlib_config(config_path: Path) -> int:
    if not config_path.exists():
        raise FileNotFoundError(f"Qlib config not found: {config_path}")
    return subprocess.call(["qrun", str(config_path)])
