"""Transparent conditional payoffs and maximum prices at fixed odds."""

from decimal import Decimal


def scenario_payoff(values, market_cap, shares):
    """Compute returns and two-sided odds when the extremes bracket the market cap."""
    bear, base, bull = (values[name] for name in ("bear", "base", "bull"))
    if not 0 <= bear < base < bull or min(market_cap, shares) <= 0:
        raise ValueError("require ordered nonnegative bear/base/bull values and positive price/shares")
    outcomes = {
        name: {"equity_value": value, "value_per_share": value / shares,
               "return_to_price": value / market_cap - 1}
        for name, value in values.items()
    }
    result = {"scenarios": outcomes, "status": "does_not_bracket_price",
              "upside_downside": None, "break_even_bull_probability": None, "bands": []}
    if bear < market_cap < bull:
        result.update(
            status="ready",
            upside_downside=(bull - market_cap) / (market_cap - bear),
            break_even_bull_probability=(market_cap - bear) / (bull - bear),
        )
    for target in (Decimal("1.5"), Decimal("2.0")):
        cap = (bull + target * bear) / (1 + target)
        result["bands"].append({
            "target_odds": target, "market_cap": cap, "price_per_share": cap / shares,
            "change_from_mark": cap / market_cap - 1,
        })
    return result
