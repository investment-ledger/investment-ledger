---
name: investment-ledger-lite
description: Reproduce a frozen equity research snapshot, three accounting checks, reverse DCF and conditional operating-scenario odds with standard-library Python.
---

# Investment Ledger Lite

Research and engineering demonstration only. No investment advice or securities recommendation.

1. **Freeze inputs.** Record the price date, currency, price, shares and amount/share scales. Mark each assumption and document its public source when using real data. Use `sources discover` to inspect the catalog and `snapshot` to reproduce the market cap.
2. **Reconcile statements.** Run `earnings` on same-scope inputs. Stop using any identity that fails or cannot be computed. Preserve source dates and filing locators alongside the research inputs.
3. **Recompute valuation.** Run `expectations` on the frozen case. Compare WACC rows and explain the operating drivers in each scenario. A binary break-even weight is conditional math. Use a separate evidence-based assessment if a probability judgment is needed.
4. **Render and read back.** Generate standalone HTML from the calculation JSON using `tools/render_research.py`. Check the frozen mark, units, scenario signs and payoff thresholds against the output. Explain assumptions and alternatives in the narrative.

Use [the quickstart](README.md#60-second-quickstart) for exact commands. The full research methodology, original-document verification and publication gates are Pro capabilities.
