---
name: investment-ledger-lite
description: Run offline financial metrics, three-scenario valuation, path-aligned reverse DCF and standalone research rendering.
---

# Investment Ledger Lite

Research and engineering demonstration only. No investment advice or securities recommendation.

1. **Freeze inputs.** Record the date, currency, price, shares, scale and public disclosure location. Label assumptions separately from reported values.
2. **Check the financials.** Use `nl.py earnings` for statement identities and `nl.py metrics batch` for same-scope operating metrics. Investigate discrepancies and nulls before relying on them.
3. **Recompute valuation.** Use `nl.py calc` for three operating paths. Read `path_implied_growth_matrix`, both matrices under `sensitivity_matrix`, the equity bridges and `warnings`. Treat values and payoff thresholds as conditional on the inputs.
4. **Render and read back.** Use `tools/render_research.py` on the Markdown report and check its figures against the calculation. Use `tools/check_visual.py` to verify both HTML layouts and optional print contact sheets.

The [offline quickstart](README.md#60-second-quickstart) uses synthetic data. See [valuation contracts](references/valuation.md) and [architecture](references/architecture.md).
