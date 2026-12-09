> **Research & engineering demonstration only. NOT investment advice or a securities recommendation.**

[简体中文](README_CN.md)

# Investment Ledger

**Deterministic AI equity research engine.** Python computes the financial math, reverse DCF and payoff odds. The LLM investigates the business, explains the assumptions and develops the strongest countercase.

[Download Lite v0.1.0 ZIP](https://github.com/investment-ledger/investment-ledger/archive/refs/tags/v0.1.0.zip) · [Run the offline Quickstart](#60-second-quickstart)

## Live Showcase

[Open the GitHub Pages showcase][showcase] · [Kweichow Moutai (Chinese)](docs/showcase/moutai.html) · [Meta Platforms (English)](docs/showcase/meta.html) · [Whitepaper](docs/whitepaper.html) · [PDF](docs/Investment_Ledger_Whitepaper.pdf)

[![Moutai and Meta public case studies with price-implied growth and operating-scenario payoffs](assets/showcase-charts.png)][showcase]

The two studies are historical, sanitized public editions. They demonstrate how operating narratives, point-in-time inputs and valuation sensitivities fit together.

![Opening views of the sanitized Moutai r72 and Meta r68 case studies](assets/showcase-first-screens.png)

![Four-layer architecture: evidence, deterministic calculation, research judgment and publication](assets/architecture.png)

## Direct LLM output vs. Investment Ledger

| Dimension | Direct LLM output | Investment Ledger |
| --- | --- | --- |
| Financial math | Calculations are part of the generated answer | Python runs the same explicit calculations against a frozen input |
| Evidence | Citation and input provenance depend on the prompt | Lite exposes explicit input assumptions. Pro adds original-document readback and source levels |
| Timing | Dates require deliberate prompt and reader checks | Lite pins the price mark. Pro adds source-cutoff checks |
| Valuation | Frequently expressed as a target or prose range | Reverse DCF across WACC, with conditional scenario returns and threshold prices |
| Research judgment | Business reasoning and numbers can mix in one draft | LLM explains commercial drivers and countercases from the calculation output |
| Delivery | Chat response | Portable, offline HTML from stored numbers. Pro adds audited publication workflows |

## 60-Second Quickstart

From the repository root with Python 3.11 or later. Standard library only, no `pip install`, network access or API key.

```sh
python3 nl.py snapshot --input examples/quickstart/case.json
python3 nl.py expectations --input examples/quickstart/case.json --output out/expectations.json
python3 tools/render_research.py --input out/expectations.json --output out/research.html
```

The synthetic mark is **USD 70.00**, with **USD 7,000.00 million** in equity capitalization. At WACC of 8%, 10% and 12%, implied annual NOPAT growth is **5.97%, 13.88% and 20.64%**. The modeled upside/downside ratio is **0.61∶1**, with a **62.10%** binary break-even bull weight. The **1.5∶1** and **2.0∶1** thresholds are **USD 59.97** and **USD 56.95** per share. Open `out/research.html` directly in a browser.

```sh
python3 nl.py earnings --input examples/quickstart/earnings.json
python3 nl.py sources discover --mcp-config config/free-mcp.example.json
```

[Architecture](references/architecture.md) · [DCF and odds formulas](references/valuation.md) · [Optional free MCP setup](references/free-mcp.md) · [Lite Skill](SKILL.md)

## Open-Core Lite and Pro

| Capability | Lite · Apache-2.0 | Pro · commercial scope |
| --- | --- | --- |
| Research methodology | Four-step workflow and three introductory guides | 40 buy-side methodology guides |
| Evidence | Public MCP inventory and explicit sample inputs | Line-level original filing PDF readback and tiered provenance |
| Checks | Basic statement reconciliation and valuation backcheck | 30+ publication and research gates |
| Models | Reverse DCF, operating-scenario odds and payoff thresholds | Sector, macro, shock and biopharma engines |
| Packaging | Standard-library CLI and Lite Skill | Self-contained deployment bundles for supported MCP hosts |
| Team integration | Config example for free public MCP sources | Custom private data sources and team integration |

## Commercial / Pro & Contact

The [Investment Ledger organization](https://github.com/investment-ledger) is the project home for release and commercial updates.

<!-- Project contact settings: <YOUR_EMAIL>, <YOUR_SUBSTACK_OR_SITE>, <PRO_WAITLIST_URL> -->

[Apache-2.0 license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

[showcase]: https://investment-ledger.github.io/investment-ledger/
