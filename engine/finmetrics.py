"""Small financial metrics with signed-input conventions."""


def fcf(operating_cash_flow, cash_capex):
    """Return CFO less cash capex, supplied as a nonnegative outflow."""
    if cash_capex < 0:
        raise ValueError("cash capex must be a nonnegative outflow")
    return operating_cash_flow - cash_capex
