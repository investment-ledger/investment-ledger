"""Price-implied NOPAT growth with a reproducible enterprise-value backcheck."""

from datetime import date
from decimal import Decimal

from .dcf import enterprise_value, terminal_terms
from .units import currency, number, positive, scale
from .valuation import scenario_payoff


def snapshot(case):
    company = case["company"]
    if not isinstance(company, str) or not company.strip():
        raise ValueError("company must be a nonempty label")
    mark = case["mark"]
    ccy = currency(mark["currency"])
    as_of = date.fromisoformat(mark["as_of"]).isoformat()
    price = positive(mark["price"], "price")
    amount_scale = mark["amount_scale"]
    raw_shares = positive(mark["shares_outstanding"], "shares_outstanding")
    shares = raw_shares * scale(mark["share_scale"], "share_scale") / scale(amount_scale, "amount_scale")
    return {
        "company": company, "currency": ccy, "as_of": as_of, "price": price,
        "market_cap": price * shares, "amount_scale": amount_scale, "model_shares": shares,
    }


def solve_growth(target, nopat, conversion, years, rate, growth, roic):
    retention, spread = terminal_terms(rate, growth, roic)
    terminal_coefficient = nopat * (1 + growth) * retention / spread / (1 + rate) ** years

    def values(factor):
        forecast = [nopat * conversion * factor ** year for year in range(1, years + 1)]
        return enterprise_value(forecast, nopat * factor ** years, rate, growth, roic)

    low = Decimal(0)
    high = max(Decimal(1), (target / terminal_coefficient) ** (Decimal(1) / years))
    for _ in range(110):
        middle = (low + high) / 2
        if sum(values(middle)) < target:
            low = middle
        else:
            high = middle
    factor = (low + high) / 2
    forecast, terminal = values(factor)
    relative_error = (forecast + terminal - target) / target
    if abs(relative_error) > Decimal("1e-12"):
        raise ValueError("reverse DCF failed its enterprise value backcheck")
    return {
        "wacc": rate, "implied_growth": factor - 1, "horizon_nopat": nopat * factor ** years,
        "terminal_pv_share": terminal / (forecast + terminal), "backcheck_relative_error": relative_error,
    }


def evaluate(case):
    mark = snapshot(case)
    dcf = case["dcf"]
    years = dcf["years"]
    if type(years) is not int or not 1 <= years <= 30:
        raise ValueError("years must be an integer from 1 to 30")
    waccs = [number(rate, "WACC") for rate in dcf["waccs"]]
    if not waccs or waccs != sorted(set(waccs)):
        raise ValueError("waccs must be nonempty and strictly increasing")
    bridge = number(dcf["equity_bridge"], "equity_bridge")
    target = positive(mark["market_cap"] - bridge, "implied enterprise value")
    nopat = positive(dcf["current_nopat"], "current_nopat")
    conversion = positive(dcf["fcff_conversion"], "fcff_conversion")
    growth = number(dcf["terminal_growth"], "terminal_growth")
    roic = number(dcf["terminal_roic"], "terminal_roic")
    rows = [solve_growth(target, nopat, conversion, years, rate, growth, roic) for rate in waccs]

    operating = case["operating_scenarios"]
    common_rate = number(operating["wacc"], "scenario WACC")
    equity_values = {}
    for role in ("bear", "base", "bull"):
        assumptions = operating[role]
        factor = positive(1 + number(assumptions["nopat_growth"], role), f"{role} annual growth factor")
        cash_conversion = positive(assumptions["fcff_conversion"], f"{role} FCFF conversion")
        forecast = [nopat * cash_conversion * factor ** year for year in range(1, years + 1)]
        pv = sum(enterprise_value(forecast, nopat * factor ** years, common_rate, growth, roic))
        equity_values[role] = pv + bridge
    return {
        **mark, "years": years, "enterprise_value_at_mark": target, "equity_bridge": bridge,
        "current_nopat": nopat, "fcff_conversion": conversion,
        "terminal_growth": growth, "terminal_roic": roic, "scenario_wacc": common_rate,
        "matrix": rows, "payoff": scenario_payoff(equity_values, mark["market_cap"], mark["model_shares"]),
    }
