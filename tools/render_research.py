"""Render Markdown or a Lite expectations artifact as an offline report."""

import argparse
from decimal import Decimal, DecimalException
from html import escape
from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nl import read_json
from tools.ledger_freeform import render_freeform


def table(title, headers, rows):
    heading = "".join(f'<th scope="col">{escape(label)}</th>' for label in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return (
        f'<div class="table table-wrap" tabindex="0" role="region" aria-label="{escape(title)}">'
        f"<table><caption>{escape(title)}</caption><thead><tr>{heading}</tr></thead>"
        f"<tbody>{body}</tbody></table></div>"
    )


def render(result):
    company = escape(result["company"])
    as_of = escape(result["as_of"])
    currency = escape(result["currency"])
    price = Decimal(result["price"])
    years = int(result["years"])
    payoff = result["payoff"]
    matrix = table(
        "Price-implied growth",
        ("WACC", "Annual NOPAT growth", "Horizon NOPAT", "Terminal PV share"),
        ((f"{Decimal(row['wacc']):.2%}", f"{Decimal(row['implied_growth']):+.2%}",
          f"{Decimal(row['horizon_nopat']):,.2f}", f"{Decimal(row['terminal_pv_share']):.2%}")
         for row in result["matrix"]),
    )
    scenarios = table(
        "Operating scenarios",
        ("Scenario", f"{currency} / share", "Return to mark"),
        ((role.capitalize(), f"{Decimal(row['value_per_share']):,.2f}",
          f"{Decimal(row['return_to_price']):+.2%}")
         for role, row in payoff["scenarios"].items()),
    )
    bands = table(
        "Payoff thresholds",
        ("Target odds", f"Threshold ({currency} / share)", "Change from mark"),
        ((f"{Decimal(row['target_odds']):.1f}∶1", f"{Decimal(row['price_per_share']):,.2f}",
          f"{Decimal(row['change_from_mark']):+.2%}") for row in payoff["bands"]),
    )
    odds = "The bear and bull outcomes do not bracket the mark. Two-sided odds are undefined."
    if payoff["status"] == "ready":
        ratio = Decimal(payoff["upside_downside"])
        probability = Decimal(payoff["break_even_bull_probability"])
        odds = (f"Upside/downside is {ratio:.2f}∶1 at the mark. "
                f"The binary break-even bull weight is {probability:.2%}.")
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{company} | Investment Ledger Lite</title>
<style>
* {{ box-sizing: border-box }}
body {{ background: #f7f5ef; color: #132923; font: 1rem/1.5 system-ui, sans-serif;
       margin: 0 auto; max-width: 58rem; padding: 1rem clamp(1rem, 4vw, 3rem) 3rem }}
h1 {{ font: 650 clamp(2rem, 6vw, 3.5rem)/1.04 Georgia, serif; margin: 1rem 0 0 }}
.disclosure {{ border-block: 1px solid #bfcac0; padding: .7rem 0; color: #365649 }}
.table {{ overflow-x: auto; margin: 1.5rem 0 }}
table {{ border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums }}
caption {{ font: bold 1.4rem Georgia, serif; padding: 0 0 .5rem; text-align: left }}
th, td {{ border-bottom: 1px solid #bbc8be; padding: .6rem .5rem; text-align: right }}
th:first-child, td:first-child {{ text-align: left }}
th {{ color: #28493e }}
</style>
<main>
<p class="disclosure">Research &amp; engineering demonstration only. No investment advice or securities recommendation.</p>
<h1>{company}</h1>
<p>Frozen mark {as_of} · {currency} {price:,.2f} per share · {years}-year forecast</p>
<p>Modeled NOPAT is expressed in {escape(result['amount_scale'])} {currency} units.</p>
{matrix}
{scenarios}
<p>{odds}</p>
{bands}
</main>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, nargs="?", help="Markdown report")
    parser.add_argument("--out-dir", type=Path, help="directory for the Markdown rendering")
    parser.add_argument("--pdf", action="store_true", help="also print the Markdown edition with Chrome")
    parser.add_argument("--chrome", help="Chrome or Chromium executable")
    parser.add_argument("--input", type=Path, help="legacy expectations JSON")
    parser.add_argument("--output", type=Path, help="legacy expectations HTML destination")
    args = parser.parse_args()
    try:
        if args.report:
            if args.input or args.output:
                parser.error("choose a Markdown report or --input and --output")
            output_dir = render_freeform(args.report, args.out_dir, pdf=args.pdf, chrome=args.chrome)
            print(f"Rendered {output_dir / 'report.html'}")
            return
        if not args.input or not args.output or args.out_dir or args.pdf or args.chrome:
            parser.error("provide a Markdown report or both --input and --output")
        output = render(read_json(args.input))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output, encoding="utf-8")
    except (OSError, ValueError, TypeError, KeyError, DecimalException) as exc:
        parser.exit(2, f"render_research: {exc}\n")
    print(f"Rendered {args.output}")


if __name__ == "__main__":
    main()
