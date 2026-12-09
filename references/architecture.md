# Architecture

| Layer | Responsibility |
| --- | --- |
| Evidence | Freeze point-in-time inputs. Record the date, currency, unit scale and disclosure location for every material actual. |
| Deterministic engine | Rebuild market capitalization, test basic accounting identities, reverse DCF and compute conditional scenario payoffs. |
| Research judgment | Explain business drivers, compare operating paths and specify evidence that could change each view. |
| Presentation | Render existing results into portable HTML. Review every displayed result against its calculation output. |

The Lite entry points operate on local JSON. Explicit `amount_scale` and `share_scale` may be `unit`, `million` or `hundred_million`. Price is per share and denominated in the named currency. Amounts in the case use the same `amount_scale`. The statements fixture uses a single scope and period. Supply signed cash movements, positive cost of revenue and nonnegative cash capex. `tolerance` is an absolute difference in the input amount scale.

`earnings` checks assets against liabilities plus equity, gross profit against revenue less cost, and closing cash against opening cash plus cash movements. It reports arithmetic agreement on supplied inputs. An identity mismatch exits 1. Invalid or incomplete input exits 2. The valuation JSON stores decimals as strings to preserve the computed precision across reads.

The public case studies demonstrate the wider system's presentation and research process. The public CLI reproduces the synthetic example. Pro includes source verification, a broader research workflow and publication gates.
