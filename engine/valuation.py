"""Transparent conditional payoffs and maximum prices at fixed odds."""

from decimal import Decimal


def scenario_payoff(values, market_cap, shares, probabilities=(), *, allow_ties=False):
    """Compute returns and two-sided odds when the extremes bracket the market cap."""
    bear, base, bull = (values[name] for name in ("bear", "base", "bull"))
    ordered = 0 <= bear <= base <= bull if allow_ties else 0 <= bear < base < bull
    if not ordered or min(market_cap, shares) <= 0:
        raise ValueError("require ordered nonnegative bear/base/bull values and positive price/shares")
    outcomes = {
        name: {"equity_value": value, "value_per_share": value / shares,
               "return_to_price": value / market_cap - 1}
        for name, value in values.items()
    }
    bracket_side = "inside"
    if market_cap <= bear:
        bracket_side = "below_bear"
    elif market_cap >= bull:
        bracket_side = "above_bull"
    result = {"scenarios": outcomes, "status": "does_not_bracket_price",
              "bracket_side": bracket_side, "probability_grid": [],
              "upside_downside": None, "break_even_bull_probability": None, "bands": []}
    if bracket_side == "inside":
        upside = outcomes["bull"]["return_to_price"]
        downside = -outcomes["bear"]["return_to_price"]
        result.update(
            upside=upside, downside=downside,
            probability_grid=[{"bull_probability": p, "expected_return": p * upside - (1 - p) * downside}
                              for p in probabilities],
            status="ready",
            upside_downside=(bull - market_cap) / (market_cap - bear),
            break_even_bull_probability=(market_cap - bear) / (bull - bear),
        )
    for band in margin_of_safety_bands(values, market_cap, shares, allow_ties=allow_ties) if bear < bull else ():
        target, cap = band["target_odds"], band["market_cap"]
        result["bands"].append({
            "target_odds": target, "market_cap": cap, "price_per_share": cap / shares,
            "change_from_mark": cap / market_cap - 1,
        })
    return result


def solve_implied_profit_growth(market_cap, equity_bridge, current_profit, conversion, years,
                                discount_rates, terminal_growth, terminal_roic):
    """Reverse an enterprise DCF at the valuation date using annual anniversary cash flows."""
    enterprise_target = market_cap - equity_bridge
    if (type(years) is not int or not 5 <= years <= 10 or len(discount_rates) != 3
            or list(discount_rates) != sorted(set(discount_rates))
            or not 0 <= terminal_growth < min(discount_rates) <= max(discount_rates) < 1
            or terminal_roic <= terminal_growth or min(enterprise_target, current_profit, conversion) <= 0):
        raise ValueError('implied growth requires 5–10 years, three increasing valid rates, '
                         'positive profit, cash conversion and EV, and sustainable terminal reinvestment')
    retention = 1 - terminal_growth / terminal_roic
    rows = []
    for i, rate in enumerate(discount_rates, 1):
        discount = 1 + rate
        explicit_coefficients = [current_profit * conversion / discount ** year for year in range(1, years+1)]
        terminal_coefficient = (current_profit * (1+terminal_growth) * retention
                                / (rate-terminal_growth) / discount ** years)

        def present_value(factor):
            discounted_terminal = terminal_coefficient * factor ** years
            discounted_explicit = sum(c * factor ** year for year, c in enumerate(explicit_coefficients, 1))
            return discounted_explicit + discounted_terminal, discounted_terminal

        # Terminal cash by itself brackets EV; explicit cash is positive and increasing.
        lower = Decimal(0)
        upper = max(Decimal(1), (enterprise_target / terminal_coefficient) ** (Decimal(1) / years) * 2)
        for _ in range(110):
            factor = (lower + upper) / 2
            if present_value(factor)[0] < enterprise_target:
                lower = factor
            else:
                upper = factor
        factor = (lower + upper) / 2
        ev, terminal_pv = present_value(factor)
        if factor <= 0 or abs(ev-enterprise_target) > enterprise_target * Decimal('1e-12'):
            raise ValueError('implied growth solution failed its enterprise value backcheck')
        horizon_profit = current_profit * factor ** years
        steady_profit = horizon_profit * (1 + terminal_growth)
        rows.append(dict(id=f'r{i}', discount_rate=rate, implied_growth=factor-1,
                         horizon_profit=horizon_profit, steady_state_profit=steady_profit,
                         steady_state_profit_multiple=steady_profit/current_profit,
                         terminal_value_share=terminal_pv/ev, backcheck_equity_value=ev+equity_bridge,
                         backcheck_relative_error=(ev-enterprise_target)/enterprise_target))
    return rows


def margin_of_safety_bands(amounts, market_cap, shares, *, allow_ties=False):
    """Maximum entry prices for the two-sided bull/bear payoff odds."""
    bear, base, bull = (amounts[role] for role in ('bear', 'base', 'bull'))
    ordered = 0 <= bear <= base <= bull and bear < bull if allow_ties else 0 <= bear < base < bull
    if not ordered or min(market_cap, shares) <= 0:
        raise ValueError('safety bands require ordered equity values and positive close and share count')
    if any(isinstance(value, float) for value in (bear, bull, market_cap, shares)):
        targets = (1.5, 2.0)
    else:
        targets = (Decimal("1.5"), Decimal("2.0"))
    bands = []
    for key, target in zip(('r15', 'r20'), targets):
        cap = (bull + target * bear) / (1 + target)
        bands.append(dict(id=key, target_odds=target, break_even_bull_probability=1 / (1 + target),
                          market_cap=cap, price_per_share=cap / shares,
                          change_from_close=cap / market_cap - 1))
    return bands
