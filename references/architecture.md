# Architecture

| Layer | Responsibility |
| --- | --- |
| Evidence | Freeze point-in-time inputs and record the disclosure location for each material actual. |
| Deterministic engine | Check accounting identities, compute metrics, value operating scenarios and reconcile the price in reverse DCF. |
| Research judgment | Explain business drivers and specify the evidence that could change a hypothesis. |
| Presentation | Render and verify a standalone report with inline assets and vector charts. |

`nl.py calc` reads a local JSON object and emits JSON to standard output. With `--out-dir` it writes `calc_result.json`. All monetary inputs and share counts must share a common multiplier, recorded in `unit_scale` (e.g. 1000000 for millions). Price is in currency units per share. Negative net cash means net debt. A metric's `null` represents an unavailable or invalid denominator or input under that formula's contract. `metrics batch` accepts a labeled object or an array of objects with optional unique `name` fields. Each item has `metric` and `inputs`. `--json` accepts a file, inline JSON or standard input via `-`. The new command outputs use JSON numbers.

`tools/render_research.py report.md --out-dir out/report` writes standalone HTML and a manifest of SHA-256 digests. The Markdown renderer supports tables, footnotes, blockquotes, `kpi` fences and strict JSON `echarts` fences. Charts use a vendored SVG runtime and print SVG. External links are reader navigation. The generated document uses a restrictive Content Security Policy. `--pdf` prints through an installed Chrome/Chromium. On macOS and Linux, `tools/check_visual.py` uses Chrome's local DevTools pipe to measure two CSS viewports, check SVGs in screen and print mode and count external requests. PDF auditing also needs `pdftoppm`.

The original flat-growth workflow uses these commands from the repository root.

```sh
python3 nl.py snapshot --input examples/quickstart/case.json
python3 nl.py expectations --input examples/quickstart/case.json --output out/expectations.json
python3 tools/render_research.py --input out/expectations.json --output out/research.html
```

That workflow accepts named `amount_scale` and `share_scale` units and preserves decimal values as strings in its JSON. The `earnings` command checks assets, gross profit and closing cash through three reconciliation identities. A failed identity exits 1. Invalid inputs exit 2.
