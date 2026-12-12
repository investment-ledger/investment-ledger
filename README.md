> **Research & engineering demonstration only. NOT investment advice or a securities recommendation.**

[简体中文](README_CN.md)

# Investment Ledger

**Deterministic equity research engine.** Python computes financial metrics, path-aligned reverse DCF and conditional payoff thresholds. The LLM investigates the business, explains the assumptions and develops the strongest countercase.

[Download Lite source ZIP](https://github.com/investment-ledger/investment-ledger/archive/refs/heads/main.zip) · [Run the offline Quickstart](#60-second-quickstart)

## Live Showcase

[Open the GitHub Pages showcase][showcase] · [Kweichow Moutai (Chinese)](docs/showcase/moutai.html) · [Meta Platforms (English)](docs/showcase/meta.html) · [Intel (Chinese)](docs/showcase/intel.html) · [Whitepaper](docs/whitepaper.html) · [PDF](docs/Investment_Ledger_Whitepaper.pdf)

[![Valuation and operating charts from the Intel, Moutai and Meta case studies](assets/showcase-charts.png)][showcase]

The public showcases pair operating drivers with dated inputs and conditional valuations. Intel uses public disclosures and an illustrative reference price.

![Opening views of the Intel, Moutai and Meta showcases](assets/showcase-first-screens.png)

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
python3 nl.py calc examples/quickstart/calc_input.json
python3 nl.py metrics batch --json examples/quickstart/metrics_batch.json
python3 tools/render_research.py examples/quickstart/report.md --out-dir out/demo
```

The first command emits three operating valuations, a path-aligned reverse DCF, two 3×3 sensitivity matrices and sanity warnings. The fictional bear case shows zero cash tax in its first-year loss. The batch reproduces eight metrics, including a **36-day cash conversion cycle**, **USD 51 million denoised free cash flow** and **12% ROIC**. Use `nl.py metrics roic --help` for a single metric's inputs.

Open `out/demo/report.html` locally. Its ECharts bundle and SVG rendering run offline. To check 1280px and 390px layouts, run `python3 tools/check_visual.py --html out/demo/report.html` on macOS or Linux with Chrome/Chromium. Add `--pdf` to the renderer for a print edition. Pass the PDF to `check_visual.py --pdf` to export six-page PNG contact sheets with `pdftoppm`.

The original `snapshot`, `expectations`, and JSON-to-HTML commands are documented in [Architecture](references/architecture.md).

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
| Models | Path-aligned reverse DCF, 3×3 sensitivities and batch financial metrics | Sector, macro, shock and biopharma engines |
| Packaging | Standard-library CLI, offline SVG rendering and Lite Skill | Self-contained deployment bundles for supported MCP hosts |
| Team integration | Config example for free public MCP sources | Custom private data sources and team integration |

## Commercial / Pro & Contact

The [Investment Ledger organization](https://github.com/investment-ledger) is the project home for release and commercial updates.

<!-- Project contact settings: <YOUR_EMAIL>, <YOUR_SUBSTACK_OR_SITE>, <PRO_WAITLIST_URL> -->

[Apache-2.0 license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

[showcase]: https://investment-ledger.github.io/investment-ledger/
