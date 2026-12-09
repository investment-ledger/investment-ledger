"""Enterprise DCF using annual cash flows discounted at year end."""


def terminal_terms(rate, growth, roic):
    """Compute the terminal cash retention fraction and capitalization rate."""
    if not 0 <= growth < rate < 1 or not growth < roic <= 1:
        raise ValueError("require 0 <= terminal growth < WACC < 1 and growth < terminal ROIC <= 1")
    return 1 - growth / roic, rate - growth


def enterprise_value(cash_flows, final_nopat, rate, growth, roic):
    """Return the present values of the forecast and the reinvestment-adjusted terminal stream."""
    if not cash_flows or final_nopat <= 0:
        raise ValueError("DCF requires forecast cash flows and positive final NOPAT")
    retention, spread = terminal_terms(rate, growth, roic)
    forecast = sum(cash / (1 + rate) ** year for year, cash in enumerate(cash_flows, 1))
    terminal = final_nopat * (1 + growth) * retention / spread / (1 + rate) ** len(cash_flows)
    return forecast, terminal
