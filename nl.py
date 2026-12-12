#!/usr/bin/env python3
"""Investment Ledger Lite command line."""

import argparse
from decimal import Decimal, DecimalException
from inspect import signature
import json
from pathlib import Path
import sys

from engine import atomic_calc, expectations, formulas
from tools import discover_sources


def read_json(path):
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream, parse_float=Decimal)
    if not isinstance(data, dict):
        raise ValueError("input must be a JSON object")
    return data


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str, ensure_ascii=False) + "\n", encoding="utf-8")


def snapshot(args):
    mark = expectations.snapshot(read_json(args.input))
    print(f"{mark['company']} | {mark['as_of']} | {mark['currency']} {mark['price']:,.2f} per share")
    print(f"Market capitalization: {mark['market_cap']:,.2f} ({mark['currency']}, {mark['amount_scale']} units)")


def evaluate(args):
    result = expectations.evaluate(read_json(args.input))
    print(f"{result['years']}-year price-implied NOPAT growth")
    for row in result["matrix"]:
        print(f"  WACC {row['wacc']:.2%}: {row['implied_growth']:+.2%}")
    payoff = result["payoff"]
    print(f"Operating scenario returns ({result['currency']} per share)")
    for role, row in payoff["scenarios"].items():
        print(f"  {role:4} {row['value_per_share']:,.2f} ({row['return_to_price']:+.2%})")
    if payoff["status"] == "ready":
        print(f"  Upside/downside: {payoff['upside_downside']:.2f}∶1")
        print(f"  Binary break-even bull weight: {payoff['break_even_bull_probability']:.2%}")
    else:
        print("  Upside/downside: undefined at this mark")
    for band in payoff["bands"]:
        print(f"  {band['target_odds']:.1f}∶1 threshold: {result['currency']} {band['price_per_share']:,.2f}")
    write_json(args.output, result)


def earnings(args):
    result = formulas.reconcile(read_json(args.input))
    print(f"{result['period']} | {result['currency']} ({result['amount_scale']} units)")
    for key, check in result["checks"].items():
        status = "PASS" if check["passed"] else "FAIL"
        print(f"  {status} {key}: reported minus calculated = {check['difference']}")
    print(f"Cash flow after capex: {result['cash_flow_after_capex']}")
    return 0 if all(row["passed"] for row in result["checks"].values()) else 1


def _json_argument(value):
    if value == "-":
        return json.load(sys.stdin, parse_float=Decimal)
    if value.lstrip().startswith(("{", "[")):
        return json.loads(value, parse_float=Decimal)
    with Path(value).open(encoding="utf-8") as stream:
        return json.load(stream, parse_float=Decimal)


def _emit(data, output=None):
    payload = json.dumps(atomic_calc.json_numbers(data), ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    if output is None:
        print(payload, end="")
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(payload, encoding="utf-8")


def calc(args):
    result = atomic_calc.calculate(read_json(args.input))
    output = args.out_dir / "calc_result.json" if args.out_dir else None
    _emit(result, output)


def _measure(metric, inputs):
    if not isinstance(metric, str) or metric not in atomic_calc.METRICS:
        raise ValueError("unknown or missing metric")
    if not isinstance(inputs, dict):
        raise ValueError("metric inputs must be an object")
    return {"metric": metric, "result": atomic_calc.METRICS[metric](**atomic_calc.metric_inputs(inputs))}


def metrics(args):
    values = {name: getattr(args, name) for name in signature(atomic_calc.METRICS[args.metric_name]).parameters}
    supplied = {key: value for key, value in values.items() if value is not None}
    if args.json is not None:
        if supplied:
            raise ValueError("choose --json or named arguments")
        supplied = _json_argument(args.json)
    else:
        supplied = {key: json.loads(value, parse_float=Decimal) for key, value in supplied.items()}
    _emit(_measure(args.metric_name, supplied))


def metrics_batch(args):
    payload = _json_argument(args.json)
    if isinstance(payload, dict):
        entries = payload.items()
    elif isinstance(payload, list):
        entries = ((None, item) for item in payload)
    else:
        raise ValueError("batch input must be an object or array")
    results = {}
    for index, (key, item) in enumerate(entries, 1):
        if not isinstance(item, dict):
            raise ValueError(f"batch item {index} must be an object")
        label = key if key is not None else item.get("name", f"item_{index}")
        if not isinstance(label, str) or not label.strip() or label in results:
            raise ValueError(f"batch item {index} requires a unique nonempty name")
        try:
            results[label] = _measure(item.get("metric"), item.get("inputs"))
        except (ValueError, TypeError, AttributeError, DecimalException) as exc:
            raise ValueError(f"{label}: {exc}") from exc
    _emit(results, args.out)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, handler, description in (
        ("snapshot", snapshot, "rebuild market capitalization at a frozen mark"),
        ("expectations", evaluate, "reverse DCF and calculate conditional payoff odds"),
        ("earnings", earnings, "check three basic accounting identities"),
    ):
        command = commands.add_parser(name, help=description)
        command.add_argument("--input", required=True, type=Path)
        if name == "expectations":
            command.add_argument("--output", required=True, type=Path)
        command.set_defaults(handler=handler)
    calculate = commands.add_parser("calc", help="run the three-scenario operating DCF")
    calculate.add_argument("input", type=Path)
    calculate.add_argument("--out-dir", type=Path, help="write calc_result.json to this directory")
    calculate.set_defaults(handler=calc)
    measures = commands.add_parser("metrics", help="calculate financial metrics")
    metric_commands = measures.add_subparsers(dest="metric_name", required=True)
    batch = metric_commands.add_parser("batch", help="calculate a labeled batch")
    batch.add_argument("--json", required=True, help="path, inline JSON, or - for standard input")
    batch.add_argument("--out", type=Path)
    batch.set_defaults(handler=metrics_batch)
    for metric, formula in sorted(atomic_calc.METRICS.items()):
        measure = metric_commands.add_parser(metric, help=formula.__doc__)
        measure.add_argument("--json", help="path, inline JSON, or - for standard input")
        for field in signature(formula).parameters:
            option = f"--{field.replace('_', '-')}"
            aliases = [option, f"--{field}"] if "_" in field else [option]
            measure.add_argument(*aliases, dest=field)
        measure.set_defaults(handler=metrics)
    sources = commands.add_parser("sources", help="inspect the public source catalog")
    actions = sources.add_subparsers(dest="action", required=True)
    discover = actions.add_parser("discover", help="list public sources without connecting to them")
    discover_sources.add_arguments(discover)
    discover.set_defaults(handler=discover_sources.show)
    args = parser.parse_args()
    try:
        return args.handler(args) or 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, DecimalException) as exc:
        if args.command == "sources":
            parser.exit(2, "nl: could not read the supplied MCP configuration\n")
        parser.exit(2, f"nl: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
