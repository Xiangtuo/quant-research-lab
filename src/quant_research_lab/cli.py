from __future__ import annotations

import argparse
from pathlib import Path

from quant_research_lab.config import LabPaths
from quant_research_lab.data.providers import DownloadRequest, make_provider, write_raw_snapshot
from quant_research_lab.data.qlib_exporter import export_qlib_artifacts
from quant_research_lab.data.storage import append_normalized, load_normalized
from quant_research_lab.backtest.report import write_json_report
from quant_research_lab.backtest.vectorbt_runner import build_momentum_signal, run_vectorbt_signal_scan
from quant_research_lab.factors.library import build_factor_set
from quant_research_lab.factors.mining import (
    factor_function_name,
    generate_llm_factor_code,
    run_rdagent_fin_quant,
    run_single_factor_code,
)
from quant_research_lab.factors.registry import append_factor_record, make_record
from quant_research_lab.factors.validation import factor_ic
from quant_research_lab.models.qlib_runner import run_qlib_config


def _symbols(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def data_download(args: argparse.Namespace) -> int:
    paths = LabPaths.from_env()
    paths.ensure()
    request = DownloadRequest(
        provider=args.provider,
        market=args.market,
        asset_type=args.asset_type,
        symbols=_symbols(args.symbols),
        start=args.start,
        end=args.end,
        interval=args.interval,
        exchange=args.exchange,
        adjust=args.adjust,
    )
    provider = make_provider(request)
    frame = provider.download(request.symbols, request.start, request.end)
    if frame.empty:
        raise RuntimeError("provider returned no rows")
    raw_path = write_raw_snapshot(frame, paths.raw, request)
    normalized_path = append_normalized(frame, paths.normalized, request.market)
    print(f"raw={raw_path}")
    print(f"normalized={normalized_path}")
    print(f"rows={len(frame)} symbols={frame['symbol'].nunique()}")
    return 0


def data_build_qlib(args: argparse.Namespace) -> int:
    paths = LabPaths.from_env()
    paths.ensure()
    frame = load_normalized(paths.normalized, args.market)
    result = export_qlib_artifacts(frame, paths.qlib_bin, args.market)
    print(f"qlib_dir={result.output_dir}")
    print(f"calendar={result.calendar_path}")
    print(f"instruments={result.instruments_path}")
    print(f"features={result.feature_dir}")
    print(f"rows={result.rows} symbols={result.symbols}")
    return 0


def factors_build(args: argparse.Namespace) -> int:
    paths = LabPaths.from_env()
    paths.ensure()
    prices = load_normalized(paths.normalized, args.market)
    factors = build_factor_set(prices, args.set)
    out_path = paths.features / args.market / f"{args.set}.parquet"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    factors.to_parquet(out_path, index=False)
    ic = factor_ic(factors, prices, horizon=args.horizon)
    ic_path = paths.features / args.market / f"{args.set}_ic.csv"
    ic.to_csv(ic_path, index=False)
    for row in ic.to_dict("records"):
        append_factor_record(
            paths.features / "registry.jsonl",
            make_record(
                name=str(row["factor"]),
                source=args.set,
                market=args.market,
                horizon=args.horizon,
                rows=int(row["rows"]),
                coverage=float(row["coverage"]),
                mean_ic=None if row["mean_ic"] != row["mean_ic"] else float(row["mean_ic"]),
                rank_ic=None if row["rank_ic"] != row["rank_ic"] else float(row["rank_ic"]),
                code=args.set,
            ),
        )
    print(f"features={out_path}")
    print(f"ic={ic_path}")
    return 0


def factors_mine(args: argparse.Namespace) -> int:
    if args.engine == "rdagent":
        return run_rdagent_fin_quant(Path(args.config) if args.config else None)
    if args.engine == "llm":
        paths = LabPaths.from_env()
        paths.ensure()
        code = generate_llm_factor_code(args.name, prompt=args.prompt, model=args.model)
        safe_name = factor_function_name(args.name)
        out = Path(args.output) if args.output else paths.features / "generated" / f"{safe_name}.py"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(code, encoding="utf-8")
        print(f"factor_template={out}")
        if args.market:
            prices = load_normalized(paths.normalized, args.market)
            factor_frame = run_single_factor_code(code, prices, args.name)
            factor_path = paths.features / args.market / f"{safe_name}.parquet"
            factor_path.parent.mkdir(parents=True, exist_ok=True)
            factor_frame.to_parquet(factor_path, index=False)
            ic = factor_ic(factor_frame, prices, horizon=args.horizon)
            ic_path = paths.features / args.market / f"{args.name}_ic.csv"
            ic.to_csv(ic_path, index=False)
            for row in ic.to_dict("records"):
                append_factor_record(
                    paths.features / "registry.jsonl",
                    make_record(
                        name=str(row["factor"]),
                        source="llm",
                        market=args.market,
                        horizon=args.horizon,
                        rows=int(row["rows"]),
                        coverage=float(row["coverage"]),
                        mean_ic=None if row["mean_ic"] != row["mean_ic"] else float(row["mean_ic"]),
                        rank_ic=None if row["rank_ic"] != row["rank_ic"] else float(row["rank_ic"]),
                        code=code,
                    ),
                )
            print(f"features={factor_path}")
            print(f"ic={ic_path}")
        return 0
    raise ValueError(f"unsupported mining engine: {args.engine}")


def model_train(args: argparse.Namespace) -> int:
    if args.engine != "qlib":
        raise ValueError(f"unsupported model engine: {args.engine}")
    return run_qlib_config(Path(args.config))


def backtest_run(args: argparse.Namespace) -> int:
    paths = LabPaths.from_env()
    paths.ensure()
    if args.engine == "qlib":
        return run_qlib_config(Path(args.config))
    if args.engine == "vectorbt":
        prices = load_normalized(paths.normalized, args.market)
        signal = build_momentum_signal(prices, lookback=args.lookback)
        result = run_vectorbt_signal_scan(prices, signal)
        report = write_json_report(paths.reports / f"vectorbt_{args.market}.json", result)
        print(f"report={report}")
        print(result)
        return 0
    raise ValueError(f"unsupported backtest engine: {args.engine}")


def report_latest(args: argparse.Namespace) -> int:
    paths = LabPaths.from_env()
    paths.ensure()
    payload = {
        "data_dir": str(paths.data),
        "reports_dir": str(paths.reports),
        "normalized_files": sorted(str(path) for path in paths.normalized.glob("**/*.parquet")),
        "feature_files": sorted(str(path) for path in paths.features.glob("**/*")),
        "report_files": sorted(str(path) for path in paths.reports.glob("**/*")),
    }
    out = write_json_report(paths.reports / "latest.json", payload)
    print(f"report={out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="qrl")
    sub = parser.add_subparsers(dest="command", required=True)

    data = sub.add_parser("data")
    data_sub = data.add_subparsers(dest="data_command", required=True)
    download = data_sub.add_parser("download")
    download.add_argument("--provider", choices=["yfinance", "akshare", "ccxt"], required=True)
    download.add_argument("--market", required=True)
    download.add_argument("--asset-type", default="equity")
    download.add_argument("--symbols", required=True)
    download.add_argument("--start", required=True)
    download.add_argument("--end")
    download.add_argument("--interval", default="1d")
    download.add_argument("--exchange", default="binance")
    download.add_argument("--adjust", default="qfq")
    download.set_defaults(func=data_download)

    build_qlib = data_sub.add_parser("build-qlib")
    build_qlib.add_argument("--market", required=True)
    build_qlib.set_defaults(func=data_build_qlib)

    factors = sub.add_parser("factors")
    factor_sub = factors.add_subparsers(dest="factor_command", required=True)
    build = factor_sub.add_parser("build")
    build.add_argument("--market", required=True)
    build.add_argument("--set", default="ta")
    build.add_argument("--horizon", type=int, default=5)
    build.set_defaults(func=factors_build)

    mine = factor_sub.add_parser("mine")
    mine.add_argument("--engine", choices=["rdagent", "llm"], default="rdagent")
    mine.add_argument("--config", default="configs/rdagent/fin_quant.env")
    mine.add_argument("--name", default="llm_momentum_volatility")
    mine.add_argument("--output")
    mine.add_argument("--prompt")
    mine.add_argument("--model")
    mine.add_argument("--market")
    mine.add_argument("--horizon", type=int, default=5)
    mine.set_defaults(func=factors_mine)

    model = sub.add_parser("model")
    model_sub = model.add_subparsers(dest="model_command", required=True)
    train = model_sub.add_parser("train")
    train.add_argument("--engine", choices=["qlib"], default="qlib")
    train.add_argument("--config", default="configs/qlib/lightgbm_alpha158.yaml")
    train.set_defaults(func=model_train)

    backtest = sub.add_parser("backtest")
    backtest.add_argument("--engine", choices=["qlib", "vectorbt"], default="qlib")
    backtest.add_argument("--config", default="configs/qlib/lightgbm_alpha158.yaml")
    backtest.add_argument("--market", default="us")
    backtest.add_argument("--lookback", type=int, default=20)
    backtest.set_defaults(func=backtest_run)

    report = sub.add_parser("report")
    report.add_argument("--latest", action="store_true", default=True)
    report.set_defaults(func=report_latest)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
