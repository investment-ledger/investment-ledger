#!/usr/bin/env python3
"""Investment Ledger Lite command line."""

import argparse
from decimal import Decimal, DecimalException
import json
from pathlib import Path

from engine import expectations, formulas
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
