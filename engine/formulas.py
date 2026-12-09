"""Fixed arithmetic identities for a single statement scope and period."""

from .finmetrics import fcf
from .units import currency, number, scale


def reconcile(data):
    """Check three supplied relationships and calculate cash flow after capex."""
    amount_scale = data["amount_scale"]
    scale(amount_scale, "amount_scale")
    result_currency = currency(data["currency"])
    period = data["period"]
    if not isinstance(period, str) or not period.strip():
        raise ValueError("period must be a nonempty label")
    tolerance = number(data.get("tolerance", 0), "tolerance")
    if tolerance < 0:
        raise ValueError("tolerance must be nonnegative")
    source = data["amounts"]

    def amount(key):
        return number(source[key], key)

    totals = {
        "assets": amount("liabilities") + amount("equity"),
        "gross_profit": amount("revenue") - amount("cost_of_revenue"),
        "closing_cash": (
            amount("opening_cash") + amount("operating_cash_flow")
            + amount("investing_cash_flow") + amount("financing_cash_flow")
            + amount("cash_fx_and_other")
        ),
    }
    checks = {}
    for key, calculated in totals.items():
        reported = amount(key)
        difference = reported - calculated
        checks[key] = {
            "reported": reported, "calculated": calculated, "difference": difference,
            "passed": abs(difference) <= tolerance,
        }
    return {
        "currency": result_currency, "period": period, "amount_scale": amount_scale,
        "tolerance": tolerance, "checks": checks,
        "cash_flow_after_capex": fcf(amount("operating_cash_flow"), amount("cash_capex")),
    }
