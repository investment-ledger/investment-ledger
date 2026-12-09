# Reverse DCF and payoff thresholds

## Implied growth

Given a price, share count and signed equity bridge, the enterprise-value target is market capitalization less the equity bridge. A positive bridge increases common equity relative to operating enterprise value.

For years 1 through N, NOPAT grows at a constant rate `x`. Cash flow to the firm equals that year's NOPAT times the input cash conversion fraction. At the horizon, terminal cash flow is next-year NOPAT times `1 − g / ROIC`. The engine discounts each annual cash flow and the terminal value at WACC.

```text
NOPAT[t]       = NOPAT[0] × (1 + x)^t
FCFF[t]        = NOPAT[t] × conversion
Terminal value = NOPAT[N] × (1 + g) × (1 − g / ROIC) / (WACC − g)
```

Lite solves for `x` by bisection independently at each WACC and reports the terminal PV share plus the residual against the enterprise-value target. The solved growth is conditional on the price and input assumptions. It is separate from management guidance and research forecasts.

## Operating scenarios

The bear, base and bull paths share WACC, terminal assumptions, horizon and bridge. Each has its own NOPAT growth and explicit-period cash conversion. Call the bear equity value `B`, bull equity value `U`, market capitalization `M` and total shares `S`. All share and amount scales are normalized before division.

```text
Scenario return             = scenario equity value / M − 1
Upside/downside at the mark = (U − M) / (M − B)            when B < M < U
Binary break-even weight    = (M − B) / (U − B)            when B < M < U
Price for target odds k     = ((U + k × B) / (1 + k)) / S
```

The base case gives a separate operating reference. The binary break-even weight specifies the bull weight that would offset the bear loss in a model with only those two endpoints. It does not estimate the chance of either outcome. If the bear and bull endpoints fail to bracket the mark, the engine still reports scenario returns and the two threshold prices, while spot odds and binary break-even weight are undefined. Thresholds hold the endpoint values fixed.
