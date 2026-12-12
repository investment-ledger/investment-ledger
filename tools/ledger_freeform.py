"""Build an offline reading edition from Markdown and ECharts option JSON."""
from __future__ import annotations

from base64 import b64encode
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import html
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from unicodedata import east_asian_width
from urllib.parse import quote, unquote, urlsplit


ASSETS = Path(__file__).resolve().parent
LICENSE_FILES = ("LICENSE", "NOTICE", "LICENSE-d3", "LICENSE-zrender")

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*(.*?)\s*$")
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
ANCHOR = re.compile(r"\s+\{#([\w][\w.-]*)\}$")
DEFINITION = re.compile(r"^ {0,3}\[([^\[\]]+)\]:[ \t]*(.*)$")
LIST_ITEM = re.compile(r"^( *)([-+*]|\d+[.)])[ \t]+(.+)$")
HORIZONTAL_RULE = re.compile(r"^ {0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})$")
UNITS = r"%|％|倍|pp|bps?|个百分点|基点|[万亿]?(?:元|美元|港元|股)(?:/股)?|美元/桶|元/吨|万股"
QUANTITY = rf"(?:[$¥￥]\s*)?(?:\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.\d+)?(?:\s*(?:{UNITS}))?"
SIGNED = rf"(?<![\da-zA-Z_./+＋－%％-])(?P<sign>[+＋−–－-])(?P<amount>{QUANTITY})(?![\da-zA-Z_./+＋－-])"
NUMBER = re.compile(rf"[+＋−–－-]?{QUANTITY}", re.I)
MONEY_UNIT = r"(?:[万亿]?(?:美元|港元|元)(?:/股|/桶|/吨|/瓶)?)"
TABLE_UNIT = rf"(?:[%％]|{MONEY_UNIT})"
TABLE_VALUE = re.compile(
    rf"(?P<sign>[+＋−–－-]?)(?P<currency>[$¥￥]?)[ \t]*"
    rf"(?P<number>\d{{1,3}}(?:,\d{{3}})+(?:\.\d+)?|\d+(?:\.\d+)?)(?:\s*(?P<unit>{TABLE_UNIT}))?"
)
TABLE_SEPARATOR = re.compile(r"\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*")
STATUS_LABELS = {"used": "已用", "partial": "部分", "missing": "缺失"}
NUMERIC_EMPTY = {"", "—", "–", "-", "n.a.", "n/a", "NA", "未知", "待补"}
LINK_TARGET = r"(?:<[^>\n]+>|(?:\\.|[^()\s]|\([^()\n]*\))+)(?:\s+[\"'][^\n]*?[\"'])?"
BINDING_FORM = r"\[(?:math|valuation|sales|evidence|trace|judgment|guidance|model):[^\]\r\n]+\]"
BINDING = rf"{BINDING_FORM}(?=$|[^\[(]|\[\^|{BINDING_FORM})"
# The model expression has its own unnamed capture, which carries no rendering data.
CELL_BINDING = re.compile(BINDING, re.I)
INLINE = re.compile(
    rf"(?P<escape>\\[\\`*_{{}}\[\]()#+\-.!|>])"
    r"|(?P<comment><!--.*?-->)"
    rf"|(?P<code>(?P<tick>`+)(?P<literal>.+?)(?<!`)(?P=tick)(?!`))"
    rf"|(?P<link>(?P<image>!)?\[(?P<label>(?:\\.|[^\[\]\n]|\[[^\[\]\n]*\])+)\]\((?P<href>{LINK_TARGET})\))"
    r"|(?P<footnote>\[\^(?P<footnote_key>[^\[\]\s]+)\])"
    rf"|(?P<binding>[ \t]*{BINDING})"
    r"|(?P<reference>\[(?P<ref_label>[^\[\]\n]+)\]\[(?P<ref_key>[^\[\]\n]*)\])"
    r"|(?P<shortcut>\[(?P<short_label>[^\[\]\n]+)\])"
    r"|(?P<auto><(?P<url>https?://[^<>\s]+)>)"
    r"|(?P<strong>\*\*(?P<strong_text>.+?)\*\*|__(?P<strong_under>.+?)__)"
    r"|(?P<emphasis>\*(?P<em_text>[^*\n]+?)\*|(?<!\w)_(?P<em_under>[^_\n]+?)_(?!\w))"
    rf"|(?P<signed>{SIGNED})", re.I,
)

STYLE = """
:root{--paper:#fff;--canvas:#f3f6f7;--ink:#18222b;--muted:#52616e;--soft:#7a8b96;--line:#dbe4e7;
  --accent:#123f5a;--accent-2:#0d2f44;--teal:#0f5c5c;--gold:#b07d2a;--blue:#1d5678;
  --pale:#f2f6f8;--up:#087146;--down:#a13132;--shadow:0 8px 24px rgba(18,38,46,.06);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
  color:var(--ink);background:var(--canvas);font-size:15.5px;line-height:1.75;-webkit-font-smoothing:antialiased}
*{box-sizing:border-box}
body{margin:0;font:inherit;line-break:strict;overflow-wrap:anywhere;background:var(--canvas)}
main{max-width:1100px;margin:24px auto 48px;padding:0 36px 56px;background:var(--paper);
  border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow);overflow:hidden}
.report-hero{background:linear-gradient(135deg,#0d2f44 0%,#123f5a 58%,#1b5b63 100%);color:#fff;
  margin:0 -36px 26px;padding:38px 42px 30px;position:relative;overflow:hidden}
.report-hero::after{content:"";position:absolute;right:-70px;top:-70px;width:280px;height:280px;
  border-radius:50%;background:rgba(255,255,255,.055);pointer-events:none}
.report-hero::before{content:"";position:absolute;right:70px;bottom:-115px;width:220px;height:220px;
  border-radius:50%;background:rgba(176,125,42,.16);pointer-events:none}
.hero-kicker{font-size:11.5px;letter-spacing:.14em;text-transform:uppercase;color:#bdd7e1;
  margin:0 0 8px;font-weight:650}
.report-title{font-size:clamp(1.75rem,4.2vw,2.45rem);line-height:1.28;font-weight:740;
  margin:0 0 .42em;letter-spacing:-.018em;color:var(--accent-2)}
.report-hero .report-title{color:#fff;margin-bottom:.36em}
.report-hero .hero-meta{font-size:12.8px;color:#b8d4de;margin:0 0 10px;line-height:1.6}
.report-hero .hero-meta strong{color:#eaf5f8;font-weight:620}
.report-hero .hero-deck{font-size:15.2px;line-height:1.68;color:#e3f1f5;max-width:940px;margin:8px 0 0}
.report-hero .hero-deck strong{color:#fff}
.report-hero .positive{color:#ffb8b2}.report-hero .negative{color:#8ce6ba}
.report-hero a{color:#d5edf5;text-decoration-color:rgba(213,237,245,.5)}
.kpi-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:18px 0 22px}
.kpi-grid.kpi-cols-2{grid-template-columns:repeat(2,minmax(0,1fr))}
.kpi-grid.kpi-cols-4{grid-template-columns:repeat(4,minmax(0,1fr))}
.kpi-grid.kpi-cols-5{display:flex;flex-wrap:wrap;justify-content:center}
.kpi-grid.kpi-cols-5 .kpi-card{flex:1 1 calc(33.333% - 12px);max-width:calc(50% - 6px)}
.kpi-card{background:#fff;border:1px solid var(--line);border-top:3px solid var(--accent);
  border-radius:10px;padding:12px 14px 11px;box-shadow:0 3px 10px rgba(18,38,46,.04)}
.kpi-label{font-size:11.8px;color:var(--muted);line-height:1.35;margin-bottom:4px}
.kpi-value{font-size:1.36rem;font-weight:740;line-height:1.25;color:var(--accent-2);
  font-variant-numeric:tabular-nums;margin-bottom:4px}
.kpi-sub{font-size:11.8px;color:var(--soft);line-height:1.45}
h2,h3,h4,h5,h6{color:var(--accent-2);line-height:1.4;scroll-margin-top:1em}
h2{font-size:1.42rem;border-bottom:2px solid var(--accent);padding-bottom:.38em;margin:1.75em 0 .68em}
h3{font-size:1.12rem;color:#123c44;margin:1.35em 0 .48em}
h4,h5,h6{font-size:1rem;color:#1c4a52;margin:1.2em 0 .4em}
p,ul,ol,dl{margin:.48em 0 1.02em}
ul,ol{padding-inline-start:1.45em}
li{margin:.32em 0}
li p:last-child,li ul:last-child,li ol:last-child{margin-bottom:0}
strong{font-weight:720;color:#0f3038}
a{color:var(--blue);text-decoration:none;border-bottom:1px dotted #8aaab5}
a:hover{color:var(--accent-2);border-bottom-color:var(--accent-2)}
a:focus-visible,.table-wrap:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
blockquote,.callout{border-left:4px solid var(--teal);background:#edf5f4;border-radius:0 10px 10px 0;
  padding:.72em 1.05em;margin:1.05em 0;color:#1e4248}
blockquote.callout-warn{border-left-color:var(--gold);background:#fbf5e9;color:#573e14}
blockquote.callout-risk{border-left-color:#b33535;background:#fbeeec;color:#63211b}
.callout-pair{display:grid;grid-template-columns:1fr;gap:8px;margin:1.05em 0}
.callout-pair blockquote{margin:0}
blockquote>:first-child{margin-top:0}blockquote>:last-child{margin-bottom:0}
hr{border:0;border-top:1px solid var(--line);margin:1.5em 0}
pre{background:var(--pale);margin:1.25em 0;padding:.8em;border-radius:8px;white-space:pre-wrap;
  overflow-wrap:anywhere;line-height:1.45}
code{font-size:.9em;font-family:ui-monospace,SFMono-Regular,Consolas,monospace}
img{display:block;max-width:100%;height:auto;margin:1em auto}
.contents{margin:0 0 1.5em;padding:.7em 1.05em;background:var(--pale);border:1px solid var(--line);
  border-radius:10px;color:var(--muted);font-size:.86rem}
.contents summary{color:var(--accent-2);font-weight:670;cursor:pointer}
.contents ul{display:flex;flex-wrap:wrap;gap:.28em 1.15em;list-style:none;margin:.42em 0 0;padding:0}
.contents li{margin:0}.contents .toc-sub{font-size:.93em}
.table-wrap{max-width:100%;overflow-x:auto;margin:1.15em 0;border:1px solid var(--line);
  border-radius:10px;background:#fff;overscroll-behavior-inline:contain}
table{width:100%;border-collapse:collapse;font-size:.9em;line-height:1.52;font-variant-numeric:tabular-nums}
th,td{padding:.56em .68em;text-align:left;vertical-align:top;border-bottom:1px solid #e7eef1}
th{white-space:nowrap;background:#eff5f8;color:#143d48;font-weight:680}
tbody tr:last-child td{border-bottom:none}
tbody tr:nth-child(even){background:#f8fbfc}
.num,.align-right{text-align:right;white-space:nowrap}.align-center{text-align:center}
.signed{font-weight:650;font-variant-numeric:tabular-nums;white-space:nowrap}
.positive{color:var(--up)}.negative{color:var(--down)}.signed-neutral{color:var(--ink);font-weight:620}
:root:lang(zh){--up:#a13132;--down:#087146}
.coverage-status{white-space:nowrap;overflow-wrap:normal;word-break:normal}
figure{margin:1.35em 0;padding:.75em .8em .65em;border:1px solid var(--line);border-radius:12px;
  background:#fff;box-shadow:0 3px 10px rgba(18,38,46,.035);break-inside:avoid}
figcaption{font-size:.84em;color:var(--muted);margin:.45em .35em 0;line-height:1.55}
.chart-screen,.chart-print{width:100%}.chart-print{display:none}
.chart-print svg{display:block;width:100%;height:auto}
.chart-error{padding:1em;color:var(--down)}
.citation{color:var(--muted);white-space:nowrap;text-decoration:none}
.citation:hover,.citation:focus-visible{text-decoration:underline}
.cite-ref{font-size:.72em;vertical-align:super;line-height:0;margin-left:.15em}
.references{color:var(--muted);font-size:.88em;margin-top:2.2em}
.references h2{font-size:1.08rem}.references li{margin:.52em 0}.citation-return{margin-left:.25em}
.references ol{padding-inline-start:2.2em}
@media screen and (max-width:760px){
  main{margin:0;border:none;border-radius:0;box-shadow:none;padding:0 16px 40px}
  .report-hero{margin:0 -16px 20px;padding:26px 18px 22px}
  .kpi-grid,.kpi-grid.kpi-cols-2,.kpi-grid.kpi-cols-4{grid-template-columns:1fr}
  figure{padding:.45em .3em .6em}.contents{padding:.6em .75em}.contents ul{display:block}
  .contents .toc-sub{margin-left:.6em}
}
@page{size:A4;margin:14mm 15mm 16mm;
  @bottom-right{content:"第 " counter(page) " / " counter(pages) " 页";font:8pt system-ui;color:#536571}}
@media print{
  :root{font-size:10.4pt;background:#fff}
  body{line-height:1.52;background:#fff;print-color-adjust:exact;-webkit-print-color-adjust:exact}
  main{max-width:none;margin:0;padding:0;border:none;border-radius:0;box-shadow:none;overflow:visible}
  .report-hero{margin:0 0 11pt;padding:14pt 18pt 12pt;border-radius:8pt;break-inside:avoid}
  .report-hero .report-title{font-size:18.5pt;margin-bottom:.28em}
  .report-hero .hero-meta{font-size:8.4pt;margin-bottom:6pt}
  .report-hero .hero-deck{font-size:9.6pt;line-height:1.58;margin-top:5pt}
  .report-title{font-size:20pt}
  .kpi-grid{gap:6.5pt;margin:8pt 0 10pt;break-inside:avoid}
  .kpi-card{padding:6.5pt 8.5pt;box-shadow:none;border-radius:6pt}
  .kpi-label{font-size:7.6pt}.kpi-value{font-size:12pt}.kpi-sub{font-size:7.4pt}
  h1,h2,h3,h4,h5,h6{break-after:avoid}p,li{orphans:3;widows:3}
  h2{font-size:13pt;margin:12pt 0 6pt}
  h3{font-size:10.6pt;margin:10pt 0 4.5pt}
  li{margin:.2em 0}
  blockquote,.callout{padding:6.5pt 9.5pt;margin:8pt 0;break-inside:avoid}
  .callout-pair{break-inside:avoid;page-break-inside:avoid;gap:6pt;margin:8pt 0}
  .callout-pair blockquote{margin:0}
  a{color:#2c5268;border-bottom:none}
  .contents{display:none}.references{margin-top:1.3em}
  .citation-return{display:none !important}
  .table-wrap{overflow:visible;border-radius:6pt;box-shadow:none}
  .table-wrap table{width:100%;font-size:var(--print-table-size,8.6pt)}
  .table-wrap.table-short{break-inside:avoid;page-break-inside:avoid}
  thead{display:table-header-group}tr{break-inside:avoid}
  th,td{padding:.4em .44em;overflow-wrap:anywhere}
  .wide-print-table th{white-space:normal}
  .wide-print-table th.coverage-status{white-space:nowrap}
  figure{box-shadow:none;border-radius:8pt;padding:8pt 9pt 6pt;margin:10pt 0}
  .chart-screen{display:none}.chart-print{display:block}
  pre{break-inside:auto}figcaption{break-before:avoid}
}
"""

CHART_SCRIPT = r"""
(() => {
  const data = JSON.parse(document.getElementById('freeform-chart-options').textContent);
  const palette = ['#245d7f', '#a45a39', '#53806d', '#856c9c', '#b08227', '#546879'];
  const fontFamily = 'system-ui, "PingFang SC", "Microsoft YaHei", sans-serif';
  const mapOptions = (entry, fn) => Array.isArray(entry) ? entry.map(fn) : fn(entry || {});
  function chartOption(source, printing) {
    const option = structuredClone(source);
    option.animation = false;
    option.color ??= palette;
    option.textStyle = {fontFamily, color: '#30495a', fontSize: 12, ...option.textStyle};
    if (option.xAxis || option.yAxis) {
      const grid = {top: option.title ? 53 : option.legend ? 42 : 28, left: 12, right: 15,
        bottom: 18, containLabel: true};
      option.grid = mapOptions(option.grid, item => ({...grid, ...item}));
      for (const axis of ['xAxis', 'yAxis']) {
        if (option[axis]) option[axis] = mapOptions(option[axis], item => ({...item,
          axisLabel: {hideOverlap: true, ...item.axisLabel}}));
      }
    }
    if (option.legend) option.legend = mapOptions(option.legend, item => ({type: 'scroll', ...item}));
    const seriesList = Array.isArray(option.series) ? option.series : option.series ? [option.series] : [];
    const horizontalBar = option.yAxis && !Array.isArray(option.yAxis) && option.yAxis.type === 'category';
    const barSeriesCount = seriesList.filter(s => s && s.type === 'bar' && !s.stack).length;
    const compactSeries = seriesList.length > 0 && seriesList.length <= 3;
    if (option.series) option.series = mapOptions(option.series, series => {
      if (series.markLine) series.markLine = {...series.markLine,
        label: {position: 'insideStartTop', backgroundColor: 'rgba(255,255,255,0.94)',
          padding: [2, 6], borderRadius: 3, color: '#222', ...series.markLine.label}};
      const pts = Array.isArray(series.data) ? series.data.length : 0;
      const numericVals = (Array.isArray(series.data) ? series.data : []).map(pt => {
        const v = typeof pt === 'object' && pt !== null ? pt.value : pt;
        return Array.isArray(v) ? v[1] : v;
      }).filter(v => typeof v === 'number' && Number.isFinite(v));
      const maxAbs = numericVals.length ? Math.max(...numericVals.map(Math.abs)) : 0;
      const hasFrac = numericVals.some(v => Math.abs(v - Math.round(v)) > 1e-6);
      const decimals = hasFrac ? (maxAbs >= 100 && barSeriesCount >= 2 ? 1 : 2) : 0;
      if (series.label === undefined && compactSeries && pts > 0 && pts <= 6
          && (series.type === 'bar' || series.type === 'line')) {
        const formatVal = ({value}) => {
          const raw = Array.isArray(value) ? value[1] : value;
          if (typeof raw !== 'number' || !Number.isFinite(raw)) return '';
          return raw.toFixed(decimals);
        };
        let nextData = series.data;
        if (series.type === 'bar' && horizontalBar && Array.isArray(series.data)) {
          nextData = series.data.map(pt => {
            const val = typeof pt === 'object' && pt !== null ? pt.value : pt;
            if (typeof val === 'number' && val < 0) {
              return typeof pt === 'object' && pt !== null
                ? {...pt, label: {position: 'left', ...pt.label}}
                : {value: pt, label: {position: 'left'}};
            }
            return pt;
          });
        }
        const denseMultiBar = series.type === 'bar' && barSeriesCount >= 3 && pts >= 5;
        series = {
          ...series,
          ...(series.type === 'bar' && barSeriesCount >= 2 ? {barGap: '15%', barCategoryGap: '28%'} : {}),
          data: nextData,
          labelLayout: {hideOverlap: true, ...series.labelLayout},
          label: {
            show: true,
            position: series.type === 'bar' && horizontalBar ? 'right' : 'top',
            fontSize: denseMultiBar ? 9 : 10.5,
            color: '#2b3e4c',
            formatter: formatVal,
          },
        };
      } else if (series.label && series.label.show) {
        series = {...series, labelLayout: {hideOverlap: true, ...series.labelLayout}};
        if (series.label.formatter === '{c}' && hasFrac) {
          series.label = {
            ...series.label,
            formatter: ({value}) => {
              const raw = Array.isArray(value) ? value[1] : value;
              return typeof raw === 'number' && Number.isFinite(raw) ? raw.toFixed(decimals) : String(raw ?? '');
            },
          };
        }
      }
      const template = series.label?.formatter;
      if (template === '{c}%' || (template === '{c}' && series.data?.some?.(point =>
          /^(?:[万亿]?(?:美元|港元|元)(?:\/股|\/桶|\/吨|\/瓶)?|[%％])$/.test(point?.unit)))) {
        series.label.formatter = ({value}) => typeof value === 'number' && Number.isFinite(value)
          ? value.toFixed(2) + template.slice(3) : String(value) + template.slice(3);
      }
      return series;
    });
    if (printing) option.tooltip = {show: false};
    else if (option.tooltip) option.tooltip = {...option.tooltip, renderMode: 'richText', confine: true};
    return option;
  }
  for (const item of data) {
    const figure = document.getElementById(item.id);
    const screen = figure.querySelector('.chart-screen');
    const print = figure.querySelector('.chart-print');
    let instance;
    try {
      const size = () => ({width: Math.max(1, screen.clientWidth),
        height: Math.round(Math.min(385, Math.max(270, screen.clientWidth * .56)))});
      const resize = () => instance.resize(size());
      instance = echarts.init(screen, null, {renderer: 'svg', ...size()});
      instance.setOption(chartOption(item.option, false));
      new ResizeObserver(resize).observe(figure);
      // A4 minus the page margins and the figure padding, at 96 CSS dpi.
      const printed = echarts.init(null, null, {renderer: 'svg', ssr: true, width: 648, height: 350});
      try {
        printed.setOption(chartOption(item.option, true));
        print.innerHTML = printed.renderToSVGString();
        print.querySelector('svg').setAttribute('aria-hidden', 'true');
      } finally {
        printed.dispose();
      }
    } catch (error) {
      if (instance) instance.dispose();
      for (const target of [screen, print]) {
        target.classList.add('chart-error');
        target.textContent = '图表无法渲染';
      }
      console.error(item.id, error);
    }
  }
})();
"""


def _comment_end(lines, index):
    end = index + 1
    while "-->" not in lines[end - 1] and end < len(lines):
        end += 1
    return end


def _fences(lines):
    index = 0
    while index < len(lines):
        if lines[index].lstrip().startswith("<!--"):
            index = _comment_end(lines, index)
            continue
        opening = FENCE.match(lines[index])
        if not opening:
            index += 1
            continue
        marker, info = opening.groups()
        if marker[0] == "`" and "`" in info:
            index += 1
            continue
        close = re.compile(rf"^ {{0,3}}{marker[0]}{{{len(marker)},}}[ \t]*$")
        end = index + 1
        while end < len(lines) and not close.match(lines[end]):
            end += 1
        language = info.split()[0].lower() if info else ""
        if language == "echarts" and end == len(lines):
            raise ValueError(f"第 {index + 1} 行的 echarts 围栏未闭合")
        yield index, min(end + 1, len(lines)), language, "\n".join(lines[index + 1:end])
        index = end + 1


def iter_echarts_blocks(markdown):
    """Yield one-based source line and raw JSON for each ECharts fence."""
    for index, _, language, payload in _fences(markdown.splitlines()):
        if language == "echarts":
            yield index + 1, payload


def _strict_object(data, description):
    def invalid_constant(value):
        raise ValueError(f"不是 JSON 有限数值：{value}")

    def unique_properties(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError("JSON 对象存在重复键")
        return result

    try:
        value = json.loads(data, parse_constant=invalid_constant, object_pairs_hook=unique_properties)
        # Python also maps an overflowing finite literal such as 1e999 to infinity.
        json.dumps(value, allow_nan=False)
    except ValueError as exc:
        raise ValueError(f"{description}：{exc}") from exc
    if not isinstance(value, dict) or not value:
        raise ValueError(f"{description}须为非空 JSON 对象")
    return value


def load_echarts_block(payload, report_path):
    """Return an ECharts option and optional figure metadata from a strict JSON fence."""
    raw = _strict_object(payload, "echarts JSON")
    source = None
    source_hash = None
    overrides = {}
    if "src" in raw:
        src = raw.get("src")
        if set(raw) - {"src", "id", "caption"} or not isinstance(src, str) or not src.strip():
            raise ValueError("echarts JSON 引用只接受 src、id 和 caption")
        relative = Path(src)
        base = Path(report_path).resolve().parent
        source = (base / relative).resolve()
        if relative.is_absolute() or not source.is_relative_to(base) or source.suffix.lower() != ".json":
            raise ValueError("echarts src 须引用报告目录内的相对 JSON 文件")
        overrides = {key: raw[key] for key in ("id", "caption") if key in raw}
        data = source.read_bytes()
        source_hash = hashlib.sha256(data).hexdigest()
        raw = _strict_object(data, f"echarts JSON {src}")
        if "src" in raw:
            raise ValueError("echarts JSON 文件只能直接定义 option")
    if "option" in raw:
        if set(raw) - {"option", "id", "caption"}:
            raise ValueError("echarts figure 只接受 option、id 和 caption")
        option, fields = raw["option"], raw
    else:
        option, fields = raw, {}
    if not isinstance(option, dict) or not option:
        raise ValueError("echarts option 须为非空 JSON 对象")
    fields = {**fields, **overrides}
    ident, caption = fields.get("id"), fields.get("caption", "")
    if ident is not None and (not isinstance(ident, str) or not re.fullmatch(r"[\w][\w.-]*", ident)):
        raise ValueError("echarts id 须为字母、数字、下划线、连字符或点组成的定位符")
    if not isinstance(caption, str):
        raise ValueError("echarts caption 须为文字")
    return {"id": ident, "caption": caption, "option": option, "source": source, "source_hash": source_hash}


def _text(fragment):
    return html.unescape(re.sub(r"<[^>]*>", "", fragment))


def _anchor(text):
    return re.sub(r"[^\w.-]+", "-", text.casefold()).strip("-_") or "section"


def _target(spec):
    match = re.match(r"(?:<([^>]+)>|(\S+?))(?:\s+(['\"])(.*?)\3)?$", spec.strip())
    return (match[1] or match[2], match[4]) if match else (spec, None)


def _cells(line):
    line = line.strip().removeprefix("|")
    if line.endswith("|") and not line.endswith(r"\|"):
        line = line[:-1]
    line = CELL_BINDING.sub(lambda match: match[0].replace("|", r"\|"), line)
    return [cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", line)]


COST_ROW_RE = re.compile(
    r"^(?!.*(?:率|毛利|利润|收入|回购|\b(?:margin|ratio|rate|revenue|profit|buybacks?)\b))"
    r".*(?:费用|成本|税金|所得税|支出|\b(?:costs?|expenses?|tax(?:es)?|expenditures?)\b)", re.I,
)
BRIDGE_HEADER_RE = re.compile(r"估值调整|股权桥|净现金桥|权益调整|权益桥|\b(?:equity|net cash) bridge\b", re.I)
CALLOUT_RISK_RE = re.compile(r"^(?:\*\*)?(?:硬伤|证伪|红线|下行风险|核心警示)")
CALLOUT_WARN_RE = re.compile(r"^(?:\*\*)?(?:反证|最强反方|风险|警示|注意|边界|受限)")


def _table_precision(cell, has_unit):
    # Leave evidence bindings and any nonnumeric prose untouched.
    parts = re.split(r"([／→])", cell)
    for index in range(0, len(parts), 2):
        part = parts[index]
        value = CELL_BINDING.sub("", part).strip().strip("*_").strip()
        if value in NUMERIC_EMPTY:
            continue
        match = TABLE_VALUE.fullmatch(value)
        if not match:
            return cell
        if not (has_unit or match["unit"] or match["currency"]):
            continue
        digits = match["number"]
        rounded = Decimal(digits.replace(",", "")).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
        parts[index] = part.replace(digits, format(rounded, ",.2f" if "," in digits else ".2f"), 1)
    return "".join(parts)


class MarkdownEdition:
    def __init__(self, source, output, *, printing=False, chart_cache=None, image_cache=None):
        self.source = source
        self.output = output
        self.printing = printing
        self.chart_cache = {} if chart_cache is None else chart_cache
        self.image_cache = {} if image_cache is None else image_cache
        self.references = {}
        self.notes = {}
        self.note_uses = {}
        self.headings = []
        self.anchors = {"report-start", "freeform-chart-options", "ledger-third-party-notices"}
        self.local_anchors = set()
        self.charts = []
        self.inputs = {}
        self.title = ""

    def _id(self, candidate, explicit=False):
        name = candidate
        suffix = 2
        if explicit and name in self.anchors:
            raise ValueError(f"报告定位符重复：{name}")
        while name in self.anchors:
            name = f"{candidate}-{suffix}"
            suffix += 1
        self.anchors.add(name)
        return self._output_anchor(name)

    def _output_anchor(self, name):
        # Chromium serializes destinations as PDF names, whose encoded length is limited.
        escaped = quote(name, safe="._-")
        if self.printing and len(escaped) > 100:
            return "section-" + hashlib.sha256(name.encode()).hexdigest()[:24]
        return name

    def _link(self, label, destination, *, image=False):
        raw, title = _target(destination)
        raw = re.sub(r"\\([()])", r"\1", raw)
        try:
            url = urlsplit(raw)
        except ValueError as exc:
            raise ValueError(f"无效 Markdown 链接：{raw}") from exc
        if url.scheme in {"http", "https"} and url.hostname:
            # Keep linked images reachable while the report itself remains offline.
            href = raw
        elif url.scheme == "mailto" and url.path:
            href = raw
        elif url.scheme or url.netloc or url.path.startswith("/") or "\\" in url.path:
            raise ValueError(f"不支持的 Markdown 链接：{raw}")
        elif not url.path or url.path == "report.html":
            if url.fragment:
                fragment = unquote(url.fragment)
                self.local_anchors.add(fragment)
                href = "#" + quote(self._output_anchor(fragment), safe="._-")
            else:
                href = "#report-start"
        else:
            local = (self.source.parent / unquote(url.path)).resolve()
            if not local.is_file():
                raise ValueError(f"Markdown 本地链接找不到文件：{raw}")
            if image:
                media = mimetypes.guess_type(local.name)[0]
                if not media or not media.startswith("image/"):
                    raise ValueError(f"Markdown 图片格式不支持：{raw}")
                if local not in self.image_cache:
                    self.image_cache[local] = local.read_bytes()
                data = self.image_cache[local]
                self.inputs[os.path.relpath(local, self.source.parent)] = hashlib.sha256(data).hexdigest()
                encoded = b64encode(data).decode("ascii")
                return f'<img src="data:{media};base64,{encoded}" alt="{html.escape(_text(label))}">'
            if self.printing:
                return f'{label} <span class="attachment-path">({html.escape(raw)})</span>'
            href = quote(os.path.relpath(local, self.output), safe="/._-")
            if url.query:
                href += "?" + url.query
            if url.fragment:
                href += "#" + url.fragment
        tooltip = f' title="{html.escape(title)}"' if title is not None else ""
        return f'<a href="{html.escape(href)}"{tooltip}>{label}</a>'

    def inline(self, text, *, links=True, neutral_signed=False):
        def substitute(match):
            if match["escape"]:
                return html.escape(match[0][1:])
            if match["code"]:
                return f'<code>{html.escape(match["literal"].strip())}</code>'
            if match["binding"] or match["comment"]:
                return ""
            if match["link"] and links:
                return self._link(self.inline(match["label"], links=False), match["href"], image=bool(match["image"]))
            if match["auto"] and links:
                return self._link(html.escape(match["url"]), match["url"])
            if match["reference"] and links:
                label = match["ref_label"]
                destination = self.references.get((match["ref_key"] or label).casefold())
                if destination:
                    return self._link(self.inline(label, links=False), destination)
            if match["shortcut"] and links:
                label = match["short_label"]
                destination = self.references.get(label.casefold())
                if destination:
                    return self._link(self.inline(label, links=False), destination)
            if match["footnote"] and links and match["footnote_key"] in self.notes:
                key = match["footnote_key"]
                if key not in self.note_uses:
                    self.note_uses[key] = (len(self.note_uses) + 1, self._id(f"fn-{_anchor(key)}"), [])
                index, target, backlinks = self.note_uses[key]
                ident = self._id(f"fnref-{_anchor(key)}")
                backlinks.append(ident)
                return (f'<sup class="cite-ref" id="{ident}"><a class="citation" href="#{target}" '
                        f'aria-label="来源 {index}">[{index}]</a></sup>')
            if match["strong"]:
                return f'<strong>{self.inline(match["strong_text"] or match["strong_under"], links=links)}</strong>'
            if match["emphasis"]:
                return f'<em>{self.inline(match["em_text"] or match["em_under"], links=links)}</em>'
            if match["signed"] and re.search(r"[1-9]", match["amount"]):
                color = "signed-neutral" if neutral_signed else ("positive" if match["sign"] in {"+", "＋"} else "negative")
                return f'<span class="signed {color}">{html.escape(match[0])}</span>'
            return html.escape(match[0])

        parts, previous = [], 0
        for match in INLINE.finditer(text):
            parts.extend((html.escape(text[previous:match.start()]), substitute(match)))
            previous = match.end()
        parts.append(html.escape(text[previous:]))
        return "".join(parts)

    def _heading(self, level, source):
        explicit = ANCHOR.search(source)
        value = self.inline(source[:explicit.start()] if explicit else source)
        plain = _text(value)
        ident = self._id(explicit[1] if explicit else _anchor(plain), explicit=bool(explicit))
        if level == 1 and not self.title:
            self.title = plain
            return f'<h1 class="report-title" id="{ident}">{value}</h1>'
        self.headings.append((level, ident, plain))
        return f'<h{level} id="{ident}">{value}</h{level}>'

    def _table(self, headers, alignment, rows):
        width = len(headers)
        rows = [(row + [""] * width)[:width] for row in rows]
        status_columns = {i for i, header in enumerate(headers) if header in {"状态", "Status", "status"}}
        zh_table = any(re.search(r"[\u3400-\u9fff]", header) for header in headers)
        table_has_unit = bool(re.search(rf"[（(]{TABLE_UNIT}[）)]", headers[0]))
        unit_columns = {i for i, header in enumerate(headers)
                        if i and re.search(rf"[（(]{TABLE_UNIT}(?:[／/][^）)]+)?[）)]", header)}
        is_bridge_table = bool(headers and BRIDGE_HEADER_RE.search(_text(headers[0])))
        rendered = []
        for row in rows:
            first_plain = _text(row[0]).strip() if row else ""
            is_cost_row = (not is_bridge_table) and bool(COST_ROW_RE.search(first_plain)) and ("回购" not in first_plain)
            cells = []
            for col, cell in enumerate(row):
                if col in status_columns and zh_table:
                    cell = STATUS_LABELS.get(cell.casefold(), cell)
                cell = _table_precision(cell, col in unit_columns or table_has_unit and col > 0)
                cells.append(self.inline(cell, neutral_signed=(is_cost_row and col > 0)))
            rendered.append(cells)
        classes = []
        for col, marker in enumerate(alignment):
            values = {re.sub(r"\[\d+\]$", "", _text(row[col])).strip() for row in rendered} - NUMERIC_EMPTY
            if marker.startswith(":") and marker.endswith(":"):
                cell_class = "align-center"
            elif marker.endswith(":") or values and all(NUMBER.fullmatch(value) for value in values):
                cell_class = "num"
            else:
                cell_class = ""
            if col in status_columns and values and values <= (STATUS_LABELS.keys() | set(STATUS_LABELS.values())):
                cell_class = (cell_class + " coverage-status").strip()
            classes.append(f' class="{cell_class}"' if cell_class else "")
        header_values = [self.inline(value) for value in headers]
        header = "".join(f'<th scope="col"{attr}>{value}</th>' for attr, value in zip(classes, header_values))
        body = "".join("<tr>" + "".join(f"<td{attr}>{value}</td>" for attr, value in zip(classes, row)) + "</tr>"
                       for row in rendered)
        # Reserve space for cell padding and distribute a readable header size on A4.
        header_ems = sum(.9 + sum(1 if east_asian_width(c) in "FW" else .6 for c in _text(value))
                         for value in header_values)
        print_size = min(8.7, round(480 / max(header_ems, 1), 1))
        wide_class = " wide-print-table" if print_size < 7.3 else ""
        short_class = " table-short" if len(rows) <= 6 else ""
        return (f'<div class="table-wrap{wide_class}{short_class}" style="--print-table-size:{max(print_size, 7.3)}pt" '
                'role="region" tabindex="0" aria-label="数据表">'
                f'<table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div>')

    def _kpi(self, payload):
        cards = []
        for raw in payload.splitlines():
            line = raw.strip().strip("|").strip()
            if not line or re.fullmatch(r"[-:| \t]+", line):
                continue
            parts = [part.strip() for part in re.split(r"[|｜]", line)]
            if len(parts) < 2:
                continue
            label = self.inline(parts[0])
            value = self.inline(parts[1])
            sub = self.inline(" · ".join(parts[2:])) if len(parts) > 2 else ""
            sub_html = f'<div class="kpi-sub">{sub}</div>' if sub else ""
            cards.append(f'<div class="kpi-card"><div class="kpi-label">{label}</div>'
                         f'<div class="kpi-value">{value}</div>{sub_html}</div>')
        if not cards:
            return ""
        cols = (" kpi-cols-2" if len(cards) in {2, 4}
                else " kpi-cols-5" if len(cards) == 5
                else " kpi-cols-4" if len(cards) == 8 else "")
        return f'<div class="kpi-grid{cols}" role="region" aria-label="核心指标">{"".join(cards)}</div>'

    def _figure(self, line, payload):
        try:
            if payload not in self.chart_cache:
                self.chart_cache[payload] = load_echarts_block(payload, self.source)
            chart = self.chart_cache[payload]
        except (OSError, UnicodeError, ValueError) as exc:
            raise ValueError(f"第 {line} 行：{exc}") from exc
        if chart["source"]:
            self.inputs[chart["source"].relative_to(self.source.parent).as_posix()] = chart["source_hash"]
        ident = self._id(chart["id"] or f"chart-{len(self.charts) + 1}", explicit=bool(chart["id"]))
        self.charts.append({"id": ident, "option": chart["option"]})
        caption_id = self._id(f"{ident}-caption") if chart["caption"] else None
        label = f'aria-describedby="{caption_id}"' if caption_id else 'aria-label="图表"'
        caption = f'<figcaption id="{caption_id}">{self.inline(chart["caption"])}</figcaption>' if caption_id else ""
        return (f'<figure id="{ident}" {label}><div class="chart-screen" role="img"></div>'
                f'<div class="chart-print"></div>{caption}<noscript>请启用 JavaScript 查看图表。</noscript></figure>')

    def _extract_definitions(self, lines, fences):
        index = 0
        while index < len(lines):
            if index in fences:
                index = fences[index][0]
                continue
            if lines[index].lstrip().startswith("<!--"):
                index = _comment_end(lines, index)
                continue
            match = DEFINITION.match(lines[index])
            if match:
                key, content = match.groups()
                store = self.notes if key.startswith("^") else self.references
                key = key[1:] if key.startswith("^") else key.casefold()
                if key in store:
                    raise ValueError(f"Markdown 引用定义重复：{key}")
                lines[index] = ""
                while index + 1 < len(lines) and lines[index + 1].startswith(("    ", "\t")):
                    index += 1
                    content += " " + lines[index].strip()
                    lines[index] = ""
                store[key] = content
            index += 1

    def _blocks(self, lines, fences, *, nested=False):
        result, paragraph = [], []

        def flush():
            if paragraph:
                text = []
                for line in paragraph:
                    if text:
                        text.append("<br>\n" if previous.endswith(("  ", "\\")) else " ")
                    previous = line
                    text.append(self.inline(line.strip().removesuffix("\\") if line.endswith("\\") else line.strip()))
                result.append("<p>" + "".join(text) + "</p>")
                paragraph.clear()

        index = 0
        while index < len(lines):
            line = lines[index]
            if index in fences:
                flush()
                end, language, payload = fences[index]
                if nested and language in {"echarts", "kpi"}:
                    raise ValueError(f"{language} 围栏须放在报告段落层级")
                if language == "echarts":
                    result.append(self._figure(index + 1, payload))
                elif language == "kpi":
                    kpi_html = self._kpi(payload)
                    if kpi_html:
                        result.append(kpi_html)
                else:
                    result.append(f'<pre><code>{html.escape(payload)}</code></pre>')
                index = end
                continue
            end = index + 1
            heading = HEADING.match(line)
            if not line.strip():
                flush()
            elif line.lstrip().startswith("<!--"):
                flush()
                end = _comment_end(lines, index)
            elif heading:
                flush()
                result.append(self._heading(len(heading[1]), heading[2]))
            elif ("|" in line and end < len(lines) and TABLE_SEPARATOR.fullmatch(lines[end])
                  and len(_cells(line)) == len(_cells(lines[end]))):
                flush()
                alignment, rows = _cells(lines[end]), []
                end += 1
                while end < len(lines) and lines[end].strip() and "|" in lines[end] and end not in fences:
                    rows.append(_cells(lines[end]))
                    end += 1
                result.append(self._table(_cells(line), alignment, rows))
            elif paragraph and re.fullmatch(r" {0,3}(?:=+|-+)\s*", line):
                result.append(self._heading(1 if "=" in line else 2, " ".join(paragraph)))
                paragraph.clear()
            elif HORIZONTAL_RULE.fullmatch(line):
                flush()
                result.append("<hr>")
            elif line.lstrip().startswith(">"):
                flush()
                quoted = [line.lstrip()[1:].removeprefix(" ")]
                while end < len(lines) and lines[end].lstrip().startswith(">"):
                    quoted.append(lines[end].lstrip()[1:].removeprefix(" "))
                    end += 1
                first_text = next((q.strip() for q in quoted if q.strip()), "")
                if CALLOUT_RISK_RE.search(first_text):
                    qcls = "callout callout-risk"
                elif CALLOUT_WARN_RE.search(first_text):
                    qcls = "callout callout-warn"
                else:
                    qcls = "callout"
                result.append(f'<blockquote class="{qcls}">{self._blocks(quoted, _fence_map(quoted), nested=True)}</blockquote>')
            elif (item := LIST_ITEM.match(line)) and len(item[1]) <= 3:
                flush()
                block, end = self._list(lines, index, item)
                result.append(block)
            else:
                paragraph.append(line)
            index = end
        flush()
        # Keep consecutive multi-callout pairs (e.g. Steelman + Falsification) together on print.
        grouped = []
        i = 0
        while i < len(result):
            if (not nested and i + 1 < len(result)
                    and result[i].startswith('<blockquote class="callout')
                    and result[i + 1].startswith('<blockquote class="callout')):
                grouped.append(f'<div class="callout-pair">{result[i]}{result[i + 1]}</div>')
                i += 2
            else:
                grouped.append(result[i])
                i += 1
        return "\n".join(grouped)

    def _list(self, lines, start, first):
        ordered = first[2][0].isdigit()
        tag = "ol" if ordered else "ul"
        start_number = int(first[2][:-1]) if ordered else 1
        attributes = f' start="{start_number}"' if start_number != 1 else ""
        index, items = start, []
        while index < len(lines) and (item := LIST_ITEM.match(lines[index])):
            if item[1] != first[1] or item[2][0].isdigit() != ordered:
                break
            width = item.start(3)
            block = [item[3]]
            index += 1
            while index < len(lines):
                continuation = index
                while continuation < len(lines) and not lines[continuation].strip():
                    continuation += 1
                if continuation >= len(lines) or not lines[continuation].startswith(" " * width):
                    break
                block.extend([""] * (continuation - index))
                block.append(lines[continuation][width:])
                index = continuation + 1
            content = self._blocks(block, _fence_map(block), nested=True)
            items.append(f"<li>{content}</li>")
            if index + 1 < len(lines) and not lines[index].strip() and LIST_ITEM.match(lines[index + 1]):
                index += 1
        return f'<{tag}{attributes}>' + "".join(items) + f"</{tag}>", index

    def render(self, markdown):
        lines = markdown.splitlines()
        fences = _fence_map(lines)
        self._extract_definitions(lines, fences)
        body = self._blocks(lines, fences)
        notes = {}
        while len(notes) < len(self.note_uses):
            key = next(key for key in self.note_uses if key not in notes)
            notes[key] = self.inline(self.notes[key])
        references = []
        for key, (index, target, backlinks) in self.note_uses.items():
            returns = "".join(f'<a class="citation citation-return" href="#{backlink}" '
                              f'aria-label="返回正文引注 {index}">↩</a>' for backlink in backlinks)
            references.append(f'<li id="{target}">{notes[key]}{returns}</li>')
        missing = self.local_anchors - self.anchors
        if missing:
            raise ValueError(f"Markdown 找不到报告定位：{', '.join(sorted(missing))}")
        toc = self._toc()
        if not self.title:
            self.title = self.source.stem
            body = f'<h1 class="report-title">{html.escape(self.title)}</h1>{toc}{body}'
        else:
            body = self._wrap_hero(body)
            if toc:
                anchor_tag = "</header>" if "</header>" in body else "</h1>"
                pos = body.index(anchor_tag) + len(anchor_tag)
                body = body[:pos] + "\n" + toc + body[pos:]
        if references:
            body += '<section class="references"><h2>来源与注释</h2><ol>' + "".join(references) + "</ol></section>"
        return body

    def _wrap_hero(self, body):
        match = re.match(r'^(\s*<h1 class="report-title"[^>]*>.*?</h1>)(.*)$', body, flags=re.S)
        if not match:
            return body
        h1_html, rest = match.groups()
        lead_paras = []
        cursor = rest
        while len(lead_paras) < 2:
            pm = re.match(r'^\s*(<p>.*?</p>)(.*)$', cursor, flags=re.S)
            if not pm:
                break
            p_html, next_cursor = pm.groups()
            plain = _text(p_html).strip()
            if len(plain) > 380:
                break
            if not lead_paras and not (
                any(tok in plain for tok in ("·", "｜", "|", "研究时点", "基准日", "估值锚", "价格锚", "Investment Ledger"))
                or "<h2" in next_cursor
            ):
                break
            lead_paras.append(p_html)
            cursor = next_cursor
        if not lead_paras:
            return body
        styled_leads = []
        for idx, p_html in enumerate(lead_paras):
            is_meta = idx == 0 and any(tok in _text(p_html) for tok in ("·", "｜", "|", "研究时点", "基准日", "估值锚", "价格锚"))
            cls = "hero-meta" if is_meta else "hero-deck"
            styled_leads.append(p_html.replace("<p>", f'<p class="{cls}">', 1))
        kicker = '<p class="hero-kicker">INVESTMENT LEDGER · DEEP RESEARCH</p>'
        return f'<header class="report-hero">{kicker}{h1_html}{"".join(styled_leads)}</header>{cursor}'

    def _toc(self):
        if not self.headings:
            return ""
        levels = {level for level, _, _ in self.headings}
        included = set(sorted(levels)[:2])
        entries = []
        for level, ident, text in self.headings:
            if level in included:
                class_name = ' class="toc-sub"' if level > min(levels) else ""
                entries.append(f'<li{class_name}><a href="#{ident}">{html.escape(text)}</a></li>')
        return ('<details class="contents" open><summary>目录</summary><nav aria-label="目录">'
                f'<ul>{"".join(entries)}</ul></nav></details>')


def _fence_map(lines):
    return {index: (end, language, payload) for index, end, language, payload in _fences(lines)}


def _safe_script(source):
    return re.sub(r"</script", lambda match: r"<\/script", source, flags=re.I)


def _script_tags(scripts):
    hashes = " ".join(
        "'sha256-" + b64encode(hashlib.sha256(source.encode("utf-8")).digest()).decode("ascii") + "'"
        for source in scripts
    )
    csp = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
           "style-src 'unsafe-inline'; img-src data: blob:; script-src " + hashes)
    return html.escape(csp), "".join(f"<script>{source}</script>" for source in scripts)


def _chrome_path(path=None):
    if path:
        return str(path)
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    candidates = [Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                  Path(os.environ.get("PROGRAMFILES", "")) / "Google/Chrome/Application/chrome.exe"]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    raise ValueError("打印 PDF 需要本机 Chrome 或用 --chrome 指定可执行文件")


def _print_pdf(browser, source, dest, profile, *, extra_flags=()):
    command = [
        browser, "--headless", "--disable-gpu", "--disable-background-networking", "--no-first-run",
        "--host-resolver-rules=MAP * ~NOTFOUND", "--no-pdf-header-footer", f"--user-data-dir={profile}",
        f"--print-to-pdf={dest}", *extra_flags, source.as_uri(),
    ]
    try:
        result = subprocess.run(command, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f"Chrome 打印超过 60 秒：{source.name}") from exc
    if not dest.is_file():
        raise ValueError(f"Chrome 打印失败：{source.name}")
    data = dest.read_bytes()
    pages = len(re.findall(rb"/Type\s*/Page\b", data))
    if not (data.startswith(b"%PDF-") and b"%%EOF" in data[-1024:] and pages > 0):
        raise ValueError(f"Chrome 打印失败：{source.name}")
    return data, pages


def _chart_assets():
    vendor = ASSETS / "vendor/echarts"
    files = {filename: (vendor / filename).read_bytes() for filename in ("echarts.min.js", *LICENSE_FILES)}
    scripts = (_safe_script(files["echarts.min.js"].decode("utf-8")), CHART_SCRIPT)
    notices = "\n\n".join(f"{filename}\n{files[filename].decode('utf-8')}" for filename in LICENSE_FILES)
    hashes = {f"vendor/echarts/{name}": hashlib.sha256(data).hexdigest() for name, data in files.items()}
    return scripts, notices, hashes


def _document(edition, body, language, bundle):
    scripts, notices, _ = bundle
    csp = html.escape("default-src 'none'; base-uri 'none'; form-action 'none'; style-src 'unsafe-inline'; img-src data:")
    chart_data = ""
    if edition.charts:
        csp, script_tags = _script_tags(scripts)
        options = json.dumps(edition.charts, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
        chart_data = f'<script type="application/json" id="freeform-chart-options">{options}</script>'
        chart_data += script_tags
        chart_data += f'<template id="ledger-third-party-notices"><pre>{html.escape(notices)}</pre></template>'
    return ('<!doctype html>\n'
            f'<html lang="{language}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta http-equiv="Content-Security-Policy" content="{csp}">'
            f'<title>{html.escape(edition.title)}</title><style>{STYLE}</style></head>'
            f'<body><main id="report-start">{body}</main>{chart_data}</body></html>\n').encode("utf-8")


def render_freeform(report_path, out_dir=None, *, pdf=False, chrome=None):
    """Render without changing the source or requiring a checkout at read time."""
    source = Path(report_path).resolve()
    output = Path(out_dir).resolve() if out_dir else source.parent / "rendered"
    data = source.read_bytes()
    markdown = data.decode("utf-8-sig")
    if not markdown.strip():
        raise ValueError("报告 Markdown 为空")
    if not pdf and (output / "report.pdf").exists():
        raise ValueError("输出目录含旧 report.pdf，请加 --pdf 或换新目录")
    edition = MarkdownEdition(source, output)
    body = edition.render(markdown)
    language = "zh-CN" if re.search(r"[\u3400-\u9fff]", markdown) else "en"
    bundle = _chart_assets() if edition.charts else ((), "", {})
    payloads = {"report.html": _document(edition, body, language, bundle)}
    pages = {}
    if pdf:
        printing = MarkdownEdition(source, output, printing=True, chart_cache=edition.chart_cache,
                                  image_cache=edition.image_cache)
        print_body = printing.render(markdown)
        with tempfile.TemporaryDirectory(prefix="ledger-freeform-print-") as directory:
            work = Path(directory)
            print_source = work / "report.html"
            print_source.write_bytes(_document(printing, print_body, language, bundle))
            rendered, count = _print_pdf(
                _chrome_path(chrome), print_source, work / "report.pdf", work / "profile",
                extra_flags=("--window-size=900,1000", "--virtual-time-budget=2500"),
            )
        if count < 1:
            raise ValueError("report.pdf 未产生可核验的 PDF 页面")
        payloads["report.pdf"], pages["report"] = rendered, count
    manifest = {
        "schema": "investment-ledger.freeform.v1",
        "inputs_sha256": {"report.md": hashlib.sha256(data).hexdigest(), **edition.inputs},
        "assets_sha256": bundle[2], "chart_ids": [chart["id"] for chart in edition.charts],
        "print_pages": pages,
        "outputs_sha256": {name: hashlib.sha256(content).hexdigest() for name, content in payloads.items()},
    }
    payloads["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ledger-freeform-", dir=output) as directory:
        staged = Path(directory)
        for name, content in payloads.items():
            (staged / name).write_bytes(content)
        for name in payloads:
            (staged / name).replace(output / name)
    return output
