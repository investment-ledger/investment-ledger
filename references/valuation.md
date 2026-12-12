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

## Path-aligned operating DCF

`nl.py calc` uses three increasing WACC inputs and a common 5–10 year horizon. Each scenario supplies scalar or year-by-year revenue growth, EBIT margin, cash tax, depreciation/revenue, capex/revenue and incremental working capital/revenue assumptions.

- Cash tax is `max(0, EBIT × cash tax rate)`. The loss-year convention omits tax refunds and carryforwards. FCFF is NOPAT plus depreciation, less capex and incremental working capital.
- The common equity bridge adds signed net cash and subtracts minority claims. Residual common equity is floored at zero before an attached declared distribution is restored. Narrow/broad cash and cum/ex-dividend results appear under `bases`.
- `path_implied_growth_matrix` keeps the base path's EBIT margin, capex, depreciation, cash tax and working-capital ratios fixed. It shifts every annual revenue growth input by a common amount and backchecks the implied enterprise value. The smooth NOPAT matrix remains available under `implied_growth_matrix` when its starting profit and conversion are positive.
- `sensitivity_matrix.by_discount_rate` crosses the three WACC rates with the bear, base and bull paths. `base_wacc_by_terminal_growth` crosses those rates with three admissible terminal growth inputs, holding the base operating path fixed. Edge inputs may produce a one-sided growth grid.
- `bracket_side` identifies `below_bear`, `inside` or `above_bull`. Break-even weights and probability-grid returns are conditional on the stated endpoints. `warnings` flag issues such as high terminal-value concentration, cash conversion discontinuity and loss-year tax treatment.
