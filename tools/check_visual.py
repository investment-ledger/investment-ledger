#!/usr/bin/env python3
"""Audit offline HTML and PDF on local Chrome and, for PDF, pdftoppm."""

import argparse
from base64 import b64encode
from contextlib import contextmanager
import html as html_lib
import json
import math
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.ledger_freeform import _chrome_path  # noqa: E402


LAYOUT_SCRIPT = r"""
(() => {
  const root = document.documentElement;
  const body = document.body;
  const expectedCharts = document.querySelectorAll('.chart-screen, .ledger-chart[data-chart]');
  const charts = [...expectedCharts].map((screen, index) => {
    const figure = screen.closest('figure');
    const print = figure?.querySelector('.chart-print') || screen;
    const visible = getComputedStyle(screen).display !== 'none' ? screen : print;
    const svg = visible?.querySelector('svg');
    const box = svg?.getBoundingClientRect();
    return {
      id: figure?.id || `chart-${index + 1}`,
      svg: Boolean(box && box.width > 20 && box.height > 20 && svg.querySelector('path,rect,line,polyline,text')),
    };
  });
  const tables = [...document.querySelectorAll('table')];
  return {
    viewport_width: innerWidth,
    client_width: root.clientWidth,
    scroll_width: root.scrollWidth,
    overflow_px: Math.max(0, root.scrollWidth - root.clientWidth, body.scrollWidth - root.clientWidth),
    charts,
    unwrapped_tables: tables.filter(t => !t.closest('.table-wrap, .ledger-table-scroll, .table')).length,
    broken_images: [...document.images].filter(img => !img.complete || !img.naturalWidth).length,
    tables_total: tables.length,
    kpi_grids: [...document.querySelectorAll('.kpi-grid')].map(g => g.querySelectorAll('.kpi-card').length),
  };
})()
"""


class DevTools:
    """A NUL-delimited Chrome DevTools pipe. It needs no listening socket or packages."""

    def __init__(self, process):
        self.process = process
        self.pending = bytearray()
        self.sequence = 0
        self.events = []
        self.session = None

    def call(self, method, **params):
        self.sequence += 1
        request = {"id": self.sequence, "method": method, "params": params}
        if self.session:
            request["sessionId"] = self.session
        self.process.stdin.write(json.dumps(request).encode() + b"\0")
        self.process.stdin.flush()
        deadline = time.monotonic() + 30
        while True:
            mark = self.pending.find(b"\0")
            if mark < 0:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([self.process.stdout], [], [], remaining)[0]:
                    raise ValueError(f"Chrome timed out during {method}")
                block = os.read(self.process.stdout.fileno(), 65536)
                if not block:
                    raise ValueError(f"Chrome closed the DevTools pipe during {method}")
                self.pending.extend(block)
                continue
            response = json.loads(self.pending[:mark])
            del self.pending[:mark + 1]
            if response.get("id") != self.sequence:
                self.events.append(response)
                continue
            if "error" in response:
                raise ValueError(f"Chrome could not execute {method}: {response['error']['message']}")
            return response.get("result", {})

    def evaluate(self, expression):
        response = self.call("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in response:
            raise ValueError("Chrome could not evaluate the layout probe")
        return response["result"].get("value")


@contextmanager
def open_page(browser):
    with tempfile.TemporaryDirectory(prefix="ledger-visual-") as directory:
        args = [
            browser, "--headless", "--disable-gpu", "--disable-background-networking",
            "--disable-component-update", "--disable-sync", "--no-first-run",
            "--host-resolver-rules=MAP * ~NOTFOUND", "--no-proxy-server",
            "--remote-debugging-pipe", f"--user-data-dir={directory}", "about:blank",
        ]
        # Chrome reads and writes the debugging protocol on descriptors 3 and 4.
        launch = ["/bin/sh", "-c", 'exec 3<&0 4>&1; exec "$@"', "chrome", *args]
        with subprocess.Popen(launch, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as process:
            pipe = DevTools(process)
            try:
                target = pipe.call("Target.createTarget", url="about:blank")["targetId"]
                pipe.session = pipe.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
                yield pipe
            finally:
                process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()


def _settle(page):
    page.evaluate("""(async () => {
      if (document.readyState !== 'complete') await new Promise(resolve => addEventListener('load', resolve, {once:true}));
      await document.fonts.ready;
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    })()""")


def probe_html_viewport(browser, html_path, width, height):
    """Measure the original document at a real CSS viewport under its original CSP."""
    with open_page(browser) as page:
        page.call("Network.enable")
        page.call("Network.setCacheDisabled", cacheDisabled=True)
        page.call("Emulation.setDeviceMetricsOverride", width=width, height=height,
                  deviceScaleFactor=1, mobile=False)
        page.call("Emulation.setEmulatedMedia", media="screen")
        nav = page.call("Page.navigate", url=Path(html_path).resolve().as_uri())
        if nav.get("errorText"):
            raise ValueError(f"Chrome could not open {html_path.name}: {nav['errorText']}")
        _settle(page)
        metrics = page.evaluate(LAYOUT_SCRIPT)
        page.call("Emulation.setEmulatedMedia", media="print")
        _settle(page)
        printed = {chart["id"]: chart["svg"] for chart in page.evaluate(LAYOUT_SCRIPT)["charts"]}
        charts = metrics["charts"]
        for chart in charts:
            chart["screen_svg"] = chart.pop("svg")
            chart["print_svg"] = printed.get(chart["id"], False)
        metrics["charts_total"] = len(charts)
        metrics["charts_ok"] = sum(chart["screen_svg"] and chart["print_svg"] for chart in charts)
        requests = [event["params"]["request"]["url"] for event in page.events
                    if event.get("method") == "Network.requestWillBeSent"]
        metrics["external_requests"] = sorted({url for url in requests
                                               if urlsplit(url).scheme not in {"file", "blob", "data", "about"}})
        metrics["failed_resources"] = sorted({event["params"]["errorText"] for event in page.events
                                               if event.get("method") == "Network.loadingFailed"})
        return metrics


def export_pdf_contact_sheets(pdf_path, out_dir, browser, *, dpi=100, per_sheet=6):
    """Render PDF pages via pdftoppm and assemble zero-dependency PNG contact sheets via Chrome."""
    destination = Path(out_dir)
    destination.mkdir(parents=True, exist_ok=True)
    # Each conversion owns its files, including when inputs shrink across reruns.
    out = Path(tempfile.mkdtemp(prefix="pdf-", dir=destination))
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        raise ValueError("PDF contact sheets require pdftoppm")
    subprocess.run(
        [pdftoppm, "-png", "-r", str(dpi), str(Path(pdf_path).resolve()), str(pages_dir / "page")],
        check=True,
        capture_output=True,
        timeout=90,
    )
    pngs = sorted(pages_dir.glob("page-*.png"))
    if not pngs:
        raise ValueError("pdftoppm produced no pages")
    sheets = []
    cols = 3
    total_sheets = math.ceil(len(pngs) / per_sheet) if pngs else 0
    for idx in range(total_sheets):
        chunk = pngs[idx * per_sheet:(idx + 1) * per_sheet]
        # Scale the sheet to the dimensions of the input pages, including landscape pages.
        cell_width = (1440 - 2 * 16 - 2 * 14) / cols - 2 * 8
        ratios = []
        for path in chunk:
            with path.open("rb") as stream:
                header = stream.read(24)
            width = int.from_bytes(header[16:20], "big")
            height = int.from_bytes(header[20:24], "big")
            ratios.append(height / width)
        rows = math.ceil(len(chunk) / cols)
        row_heights = [cell_width * max(ratios[i:i + cols]) + 44 for i in range(0, len(ratios), cols)]
        cards = []
        for p in chunk:
            b64 = b64encode(p.read_bytes()).decode("ascii")
            label = p.stem
            cards.append(
                f'<div class="cell"><div class="badge">{html_lib.escape(label)}</div>'
                f'<img src="data:image/png;base64,{b64}" alt="{html_lib.escape(label)}"></div>'
            )
        sheet_html = (
            "<!doctype html><html><head><meta charset='utf-8'><style>"
            "body{margin:16px;background:#eef2f5;font-family:system-ui,sans-serif}"
            f".grid{{display:grid;grid-template-columns:repeat({cols},1fr);gap:14px}}"
            ".cell{background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:8px;box-shadow:0 1px 4px rgba(0,0,0,.08)}"
            ".badge{font-size:13px;font-weight:700;color:#1e3a5f;margin-bottom:6px}"
            "img{width:100%;height:auto;display:block;border:1px solid #e2e8f0}"
            "</style></head><body>"
            f"<div class='grid'>{''.join(cards)}</div></body></html>"
        )
        sheet_png = out / f"contact_sheet_{idx + 1}.png"
        with tempfile.TemporaryDirectory(prefix="ledger-sheet-") as tmp:
            work = Path(tmp)
            html_file = work / "sheet.html"
            html_file.write_text(sheet_html, encoding="utf-8")
            height = math.ceil(sum(row_heights) + 32 + (rows - 1) * 14)
            cmd = [
                browser, "--headless", "--disable-gpu", "--disable-background-networking",
                "--no-first-run", "--host-resolver-rules=MAP * ~NOTFOUND",
                f"--user-data-dir={work / 'profile'}",
                f"--window-size=1440,{height}",
                f"--screenshot={sheet_png.resolve()}",
                html_file.as_uri(),
            ]
            staging = work / "sheet.png"
            cmd[-2] = f"--screenshot={staging}"
            subprocess.run(cmd, check=True, capture_output=True, timeout=60)
            if not staging.is_file() or staging.stat().st_size <= 1000:
                raise ValueError(f"Chrome did not render contact sheet {idx + 1}")
            shutil.copyfile(staging, sheet_png)
        sheets.append(str(sheet_png))
    return {
        "pages": len(pngs),
        "page_pngs": [str(p) for p in pngs],
        "contact_sheets": sheets,
    }


def audit_visual(*, html_path=None, pdf_path=None, out_dir=None, chrome=None, viewports=((1280, 900), (390, 844))):
    """Run responsive HTML viewport checks and optional PDF contact-sheet export."""
    browser = _chrome_path(chrome)
    issues = []
    report = {"viewports": {}, "pdf": None, "issues": issues}
    if html_path:
        hp = Path(html_path).resolve()
        if not hp.is_file():
            raise ValueError(f"HTML 文件不存在：{hp}")
        for w, h in viewports:
            key = f"{w}x{h}"
            metrics = probe_html_viewport(browser, hp, w, h)
            report["viewports"][key] = metrics
            if metrics["overflow_px"] > 0:
                issues.append(
                    f"HTML {key} 视图存在横向溢出 +{metrics['overflow_px']}px"
                    f"（scrollWidth={metrics['scroll_width']} > clientWidth={metrics['client_width']}）"
                )
            if metrics["viewport_width"] != w or metrics["client_width"] != w:
                issues.append(f"HTML {key}: actual CSS viewport does not match the requested width")
            if metrics["external_requests"]:
                issues.append(f"HTML {key}: {len(metrics['external_requests'])} external requests")
            if metrics["failed_resources"]:
                issues.append(f"HTML {key}: {len(metrics['failed_resources'])} resources failed")
            if metrics["charts_total"] > metrics["charts_ok"]:
                bad = [c["id"] for c in metrics["charts"] if not (c["screen_svg"] and c["print_svg"])]
                issues.append(f"HTML {key} 视图存在未完整渲染的图表：{', '.join(bad)}")
            if metrics["unwrapped_tables"] > 0:
                issues.append(f"HTML {key} 视图存在 {metrics['unwrapped_tables']} 张未包入 .table-wrap 的表格")
            if metrics["broken_images"] > 0:
                issues.append(f"HTML {key} 视图存在 {metrics['broken_images']} 张无法加载的图片")
    if pdf_path:
        out_dir = out_dir or Path(pdf_path).resolve().parent / "visual"
        pp = Path(pdf_path).resolve()
        if not pp.is_file():
            raise ValueError(f"PDF 文件不存在：{pp}")
        pdf_info = export_pdf_contact_sheets(pp, out_dir, browser)
        report["pdf"] = pdf_info
    if out_dir:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "visual_report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return report, issues


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, help="离线阅读版 HTML 路径（检测 1280px 桌面与 390px 移动溢出与图表）")
    parser.add_argument("--pdf", type=Path, help="离线 PDF 路径（导出逐页 PNG 与拼图 Contact Sheet）")
    parser.add_argument("--out-dir", type=Path, help="输出 visual_report.json、逐页 PNG 与拼图目录")
    parser.add_argument("--chrome", help="可选指定本机 Chrome/Chromium 可执行路径")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if not args.html and not args.pdf:
        raise SystemExit("至少需要提供 --html 或 --pdf")
    try:
        report, issues = audit_visual(
            html_path=args.html, pdf_path=args.pdf, out_dir=args.out_dir, chrome=args.chrome,
        )
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"FAIL 视觉体检未完成：{exc}", file=sys.stderr)
        return 2
    for issue in issues:
        print(f"FAIL {issue}")
    summary_parts = []
    for vp, m in report["viewports"].items():
        summary_parts.append(f"{vp} 溢出 {m['overflow_px']}px · 图表 {m['charts_ok']}/{m['charts_total']} · 外部请求 {len(m['external_requests'])}")
    if report["pdf"]:
        summary_parts.append(
            f"PDF {report['pdf']['pages']} 页 · 拼图 {len(report['pdf']['contact_sheets'])} 张"
        )
    prefix = f"FAIL {len(issues)} 项" if issues else "PASS 视觉体检通过"
    print(f"{prefix}（{'；'.join(summary_parts)}）")
    return int(bool(issues))


if __name__ == "__main__":
    sys.exit(main())
