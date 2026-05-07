from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import textwrap
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd


def run_rdagent_fin_quant(env_file: Path | None = None) -> int:
    if shutil.which("rdagent") is None:
        raise RuntimeError("rdagent executable not found; install with pip install -e '.[rdagent]'")
    env = os.environ.copy()
    if env_file and env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            env[key.strip()] = value.strip()
    return subprocess.call(["rdagent", "fin_quant"], env=env)


def generate_llm_factor_code(name: str, prompt: str | None = None, model: str | None = None) -> str:
    """Generate factor code with an OpenAI-compatible client, or a deterministic fallback."""
    if not prompt or not os.getenv("OPENAI_API_KEY"):
        return generate_llm_factor_template(name, prompt)

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("install the llm extra first: pip install -e '.[llm]'") from exc

    client_kwargs = {}
    if os.getenv("OPENAI_API_BASE"):
        client_kwargs["base_url"] = os.getenv("OPENAI_API_BASE")
    client = OpenAI(**client_kwargs)
    response = client.chat.completions.create(
        model=model or os.getenv("CHAT_MODEL", "gpt-4o"),
        messages=[
            {
                "role": "system",
                "content": (
                    "You write Python factor functions for quantitative research. "
                    "Return only Python code. The code must define one function named "
                    f"{factor_function_name(name)}(prices: pd.DataFrame) -> pd.Series. "
                    "Use only pandas/numpy and past/current rows within each symbol group. "
                    "Do not read files, call network APIs, or use future returns."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )
    code = response.choices[0].message.content or ""
    return strip_code_fence(code)


def generate_llm_factor_template(name: str, prompt: str | None = None) -> str:
    func_name = factor_function_name(name)
    description = (prompt or "20-day momentum minus 20-day volatility").replace('"""', "'''")
    return f'''from __future__ import annotations

import pandas as pd


def {func_name}(prices: pd.DataFrame) -> pd.Series:
    """Generated fallback factor: {description}."""
    close = prices.groupby("symbol")["close"]
    returns = close.pct_change()
    momentum = close.pct_change(20)
    volatility = returns.groupby(prices["symbol"]).rolling(20).std().reset_index(level=0, drop=True)
    return momentum - volatility
'''


def run_single_factor_code(code: str, prices: pd.DataFrame, name: str) -> pd.DataFrame:
    func_name = factor_function_name(name)
    compile(code, f"<{func_name}>", "exec")
    with NamedTemporaryFile("w", suffix=".py", encoding="utf-8", delete=False) as handle:
        handle.write(code)
        module_path = Path(handle.name)
    try:
        spec = importlib.util.spec_from_file_location(f"_qrl_factor_{func_name}", module_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("failed to load generated factor module")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        factor_func = getattr(module, func_name)
        values = factor_func(prices.copy())
    finally:
        module_path.unlink(missing_ok=True)
    if not isinstance(values, pd.Series):
        raise TypeError(f"{func_name} must return a pandas Series")
    if len(values) != len(prices):
        raise ValueError(f"{func_name} returned {len(values)} rows for {len(prices)} price rows")
    out = prices[["datetime", "symbol", "market"]].copy()
    out[name] = values.reset_index(drop=True)
    return out


def factor_function_name(name: str) -> str:
    safe = "".join(char.lower() if char.isalnum() else "_" for char in name)
    safe = "_".join(part for part in safe.split("_") if part)
    if not safe:
        safe = "llm_factor"
    if safe[0].isdigit():
        safe = f"factor_{safe}"
    return safe


def strip_code_fence(text: str) -> str:
    stripped = text.strip()
    if not stripped.startswith("```"):
        return stripped
    lines = stripped.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return textwrap.dedent("\n".join(lines)).strip() + "\n"
