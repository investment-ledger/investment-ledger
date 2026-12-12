"""Financial metrics for comparable periods in a consistent amount scale."""


def _ok(*xs):
    return all(x is not None for x in xs)


def pct_change(new, old):
    if not _ok(new, old) or old == 0:
        return None
    return (new - old) / abs(old)


# F01 DSO（季度主口径）
def dso_quarter(ar_end, rev_q, days_in_q):
    """期末应收 ÷ 当季收入 × 当季天数。"""
    if not _ok(ar_end, rev_q, days_in_q) or ar_end < 0 or min(rev_q, days_in_q) <= 0:
        return None
    return ar_end / rev_q * days_in_q


def dso_period(ar_end, rev_period, days_in_period):
    """期末应收 ÷ 期间（如 9 个月）收入 × 期间天数。只用于复现他人口径，不作主口径。"""
    return dso_quarter(ar_end, rev_period, days_in_period)


# F02 DSO（平均应收）
def dso_avg(ar_begin, ar_end, rev_q, days_in_q):
    if not _ok(ar_begin, ar_end) or min(ar_begin, ar_end) < 0:
        return None
    return dso_quarter((ar_begin + ar_end) / 2, rev_q, days_in_q)


# F03 并购调整：剔除并表带入的应收和收入
def dso_ex_acquisition(ar_end, acquired_ar, rev_q, acquired_rev, days_in_q):
    """acquired_ar 未披露时返回 None（不能假设为 0）。"""
    if not _ok(ar_end, acquired_ar, rev_q, acquired_rev):
        return None
    return dso_quarter(ar_end - acquired_ar, rev_q - acquired_rev, days_in_q)


# F04 递延收入覆盖月数
def deferred_cover_months(deferred_total, rev_q, months_in_q=3):
    """期末递延收入 ÷ 当季月均收入。"""
    if not _ok(deferred_total, rev_q) or rev_q <= 0:
        return None
    return deferred_total / (rev_q / months_in_q)


def deferred_cover_months_period(deferred_total, rev_period, months_in_period):
    """对期间月均收入（如 9M ÷ 9）。辅助口径。"""
    return deferred_cover_months(deferred_total, rev_period, months_in_period)


# F05 自由现金流
def fcf(operating_cash_flow, cash_capex):
    """Return operating cash flow less cash capex, supplied as a nonnegative outflow."""
    if not _ok(operating_cash_flow, cash_capex):
        return None
    if cash_capex < 0:
        raise ValueError("cash capex must be a nonnegative outflow")
    return operating_cash_flow - cash_capex


def fcf_incl_leases(ocf, capex_cash, finance_lease_principal):
    if not _ok(ocf, capex_cash, finance_lease_principal):
        return None
    return ocf - capex_cash - finance_lease_principal


def capex_all_in(capex_cash, ppe_in_payables_change=None, ppe_other_financed=None):
    """F05 补充：现金购建 + 应付未付的 PPE 变动 + 其他融资购置。任一缺失返回 None（不当 0）。"""
    if not _ok(capex_cash, ppe_in_payables_change, ppe_other_financed):
        return None
    return capex_cash + ppe_in_payables_change + ppe_other_financed


# F06 现金跑道
def net_burn(capex_next_q, ocf_next_q):
    if not _ok(capex_next_q, ocf_next_q):
        return None
    return capex_next_q - ocf_next_q


def runway_quarters(cash_plus_securities, burn_per_q):
    """burn ≤ 0（不烧钱）返回 None，表示不适用。"""
    if not _ok(cash_plus_securities, burn_per_q) or burn_per_q <= 0:
        return None
    return cash_plus_securities / burn_per_q


# F07 稀释
def dilution(shares_before, shares_after, preferred_conversion=0):
    """返回 (账面股数变化, 经济稀释)。优先股转换原本就有经济权益，不计入经济稀释。
    preferred_conversion 未知时传 None，经济稀释返回 None。"""
    if not _ok(shares_before, shares_after) or shares_before <= 0 or shares_after < 0:
        return None, None
    headline = shares_after / shares_before - 1
    if preferred_conversion is None:
        return headline, None
    if not 0 <= preferred_conversion <= shares_after:
        return headline, None
    return headline, (shares_after - preferred_conversion) / shares_before - 1


# F08 非经常
def ex_items(base, items):
    """base 减去 items（dict 名称→金额，收益为正）。返回 (扣除后, 扣除合计)。缺值项跳过并在名单里返回。"""
    if base is None:
        return None, None
    total = sum(v for v in items.values() if v is not None)
    return base - total, total


# F09 有效税率
def effective_tax_rate(tax_provision, pretax):
    """tax_provision：费用为正、收益为负。"""
    if not _ok(tax_provision, pretax) or pretax == 0:
        return None
    return tax_provision / pretax


# F10 分部倍数
def segment_value(profit, multiples):
    if profit is None:
        return None
    return tuple(profit * m for m in multiples)


# F11 单位产能收入
def revenue_per_capacity(rev_q, cap_begin, cap_end, quarters_per_year=4):
    """当季收入年化 ÷ 季内平均产能。单位由调用方保证（如 美元 / 瓦）。"""
    if not _ok(rev_q, cap_begin, cap_end) or cap_begin + cap_end <= 0:
        return None
    return rev_q * quarters_per_year / ((cap_begin + cap_end) / 2)


# D2 文字分析门槛
def materiality(change_pct=None, amount=None, total_assets=None, revenue=None,
                in_guidance=False, in_crosscheck=False, in_signals=False):
    """满足任一条件 → True：变动 >20% 且金额 >总资产 1%（或 >收入 2%）；在指引台账；在交叉检验；在上期信号。"""
    if in_guidance or in_crosscheck or in_signals:
        return True
    if change_pct is None or amount is None or abs(change_pct) <= 0.20:
        return False
    big = (total_assets and abs(amount) > 0.01 * total_assets) or (revenue and abs(amount) > 0.02 * revenue)
    return bool(big)


# ---------------- 扩展公式（F12–F18） ----------------

# F12 客户预付款调整后的现金流（预付款计入 OCF 但经济上近似融资）
def prepay_adjusted_cash(ocf, prepay, capex_cash):
    """返回 (调整后 OCF, 调整后 FCF)。prepay 未披露返回 (None, None)，不能当 0；0 是披露为 0。"""
    if not _ok(ocf, prepay, capex_cash):
        return None, None
    adj = ocf - prepay
    return adj, adj - capex_cash


# F13 增量集中度：各项同比增量占总同比增量的比例
def increment_shares(now, prior):
    """now / prior：{名称: 数值}，同名同口径。任一项缺失或总增量 ≤ 0 返回 None。"""
    if set(now) != set(prior) or any(v is None for v in list(now.values()) + list(prior.values())):
        return None
    total = sum(now.values()) - sum(prior.values())
    if total <= 0:
        return None
    return {k: (now[k] - prior[k]) / total for k in now}


# F14 资本强度
def capex_ratios(capex, revenue, ocf, depreciation, da=None):
    """返回 {capex_rev, capex_ocf, capex_dep, capex_da, dep_rev}，缺输入的项为 None。"""
    def div(a, b):
        return None if not _ok(a, b) or b == 0 else a / b
    return {"capex_rev": div(capex, revenue), "capex_ocf": div(capex, ocf), "capex_dep": div(capex, depreciation),
            "capex_da": div(capex, da), "dep_rev": div(depreciation, revenue)}


# F15 非 GAAP 加回项占 EPS 的比例
def addback_share(addbacks, tax_rate, shares, eps_nongaap):
    """addbacks：加回项金额列表（SBC、摊销、重组…）。税后按非 GAAP 税率近似。返回 dict。"""
    if any(a is None for a in addbacks) or not _ok(tax_rate, shares, eps_nongaap) or shares <= 0 or eps_nongaap == 0:
        return None
    total = sum(addbacks)
    after = total * (1 - tax_rate)
    return {"total": total, "after_tax": after, "per_share": after / shares, "share_of_eps": after / shares / eps_nongaap}


# F16 EPS 同比桥（顺序替换：营业利润 → 非经营项 → 税率 → 优先股股息 → 股数；各步之和严格等于总变化）
def _eps(c):
    return ((c["oi"] + c["nonop"]) * (1 - c["tax"]) - c["pref"]) / c["shares"]


def eps_bridge(c0, c1):
    """c0 / c1：{oi, nonop, tax, pref, shares}，同单位（nonop 含利息费用，为净额）。
    返回 {start, steps:[(名称, 变化)], end, total}。顺序固定，各项依赖顺序，只作测算。"""
    keys = ("oi", "nonop", "tax", "pref", "shares")
    if any(c.get(k) is None for c in (c0, c1) for k in keys) or c0["shares"] <= 0 or c1["shares"] <= 0:
        return None
    labels = {"oi": "非 GAAP 营业利润", "nonop": "利息与非经营项", "tax": "税率", "pref": "优先股股息", "shares": "股数"}
    cur, steps = dict(c0), []
    prev = _eps(cur)
    start = prev
    for k in keys:
        cur[k] = c1[k]
        now = _eps(cur)
        steps.append((labels[k], now - prev))
        prev = now
    return {"start": start, "steps": steps, "end": prev, "total": prev - start}


# F17 杠杆分层：报表净债务 → 加经营租赁负债 → 加尚未开始的租赁承诺
def leverage_layers(debt_total, cash_total, op_lease_liab=None, commitments=None):
    """返回 [(层名, 金额)]。缺的层不输出，不当 0。"""
    if not _ok(debt_total, cash_total):
        return []
    out = [("报表净债务", debt_total - cash_total)]
    if op_lease_liab is not None:
        out.append(("+ 经营租赁负债", out[-1][1] + op_lease_liab))
        if commitments is not None:
            out.append(("+ 尚未开始的租赁承诺（披露额，不是债务；是否折现未说明）", out[-1][1] + commitments))
    return out


# F18 债务公允价值 / 账面（折价幅度；利率与利差未拆分）
def debt_fv_ratio(fair, carrying):
    if not _ok(fair, carrying) or carrying <= 0:
        return None
    return fair / carrying


# Cross-period financial dissection. All flows must cover like-for-like periods.
def incremental_gm(revenue, revenue_prior, gross_profit, gross_profit_prior):
    """Change in gross profit per change in revenue; undefined for flat sales."""
    if not _ok(revenue, revenue_prior, gross_profit, gross_profit_prior) or revenue == revenue_prior:
        return None
    return (gross_profit - gross_profit_prior) / (revenue - revenue_prior)


def roic(nopat, invested_capital_begin, invested_capital_end):
    """Unlevered NOPAT over the average of matched beginning and ending capital."""
    if not _ok(nopat, invested_capital_begin, invested_capital_end):
        return None
    capital = (invested_capital_begin + invested_capital_end) / 2
    return nopat / capital if capital > 0 else None


def dupont_roe(net_income, revenue, assets_begin, assets_end, equity_begin, equity_end):
    """Three-factor ROE using average total assets and matched equity."""
    if not _ok(net_income, revenue, assets_begin, assets_end, equity_begin, equity_end):
        return None
    assets = (assets_begin + assets_end) / 2
    equity = (equity_begin + equity_end) / 2
    if min(revenue, assets, equity) <= 0:
        return None
    return {"net_margin": net_income / revenue, "asset_turnover": revenue / assets,
            "equity_multiplier": assets / equity, "roe": net_income / equity}


def fcf_denoise(ocf, capex_cash, ocf_adjustments):
    """Remove explicitly identified signed cash effects from reported OCF.

    A positive effect increased reported OCF. An empty map confirms no
    adjustments in this scope; a missing effect leaves the result unknown.
    """
    if not _ok(ocf, ocf_adjustments) or not _ok(*ocf_adjustments.values()):
        return None
    clean = ocf - sum(ocf_adjustments.values())
    return {"denoised_ocf": clean, "denoised_fcf": fcf(clean, capex_cash)}


def dso(ar_end, rev_q, days_in_q):
    """Period-end DSO on the matching quarter's revenue and actual days."""
    return dso_quarter(ar_end, rev_q, days_in_q)


def margin_of_safety(bear, base, bull, price, shares):
    """1.5:1 and 2:1 threshold prices from three common-equity amounts."""
    from decimal import Decimal
    from .valuation import margin_of_safety_bands

    if not _ok(bear, base, bull, price, shares):
        return None
    bear, base, bull, price, shares = map(lambda value: Decimal(str(value)), (bear, base, bull, price, shares))
    return margin_of_safety_bands({"bear": bear, "base": base, "bull": bull}, price * shares, shares)


def dividend_yield(dividends_per_share, price):
    """A separately documented dividend window on the anchored share price."""
    return dividends_per_share / price if _ok(dividends_per_share, price) and price > 0 else None


def working_capital_cycle(ar_end, inventory_end, ap_end, revenue, cogs, days,
                          ar_begin=None, inventory_begin=None, ap_begin=None):
    """Cash conversion cycle (DSO + DIO - DPO) on matched period revenue, COGS and days."""
    if not _ok(days) or days <= 0:
        return None
    def balance(begin, end):
        if end is None or end < 0 or (begin is not None and begin < 0):
            return None
        return end if begin is None else (begin + end) / 2

    ar = balance(ar_begin, ar_end)
    inv = balance(inventory_begin, inventory_end)
    ap = balance(ap_begin, ap_end)
    dso_days = ar / revenue * days if _ok(ar, revenue) and ar >= 0 and revenue > 0 else None
    dio_days = inv / cogs * days if _ok(inv, cogs) and inv >= 0 and cogs > 0 else None
    dpo_days = ap / cogs * days if _ok(ap, cogs) and ap >= 0 and cogs > 0 else None
    ccc_days = dso_days + dio_days - dpo_days if _ok(dso_days, dio_days, dpo_days) else None
    if not any(v is not None for v in (dso_days, dio_days, dpo_days)):
        return None
    return {"dso": dso_days, "dio": dio_days, "dpo": dpo_days, "ccc": ccc_days}


def adjusted_liquidity(current_assets, current_liabilities,
                       extra_liquid_assets=0, bill_financing_liabilities=0):
    """Compare reported current ratio against an explicitly documented liquid-asset / bill adjustment."""
    if not _ok(current_assets, current_liabilities) or current_assets < 0 or current_liabilities <= 0:
        return None
    extra = 0 if extra_liquid_assets is None else extra_liquid_assets
    bills = 0 if bill_financing_liabilities is None else bill_financing_liabilities
    if min(extra, bills) < 0:
        return None
    reported = current_assets / current_liabilities
    adj_assets = current_assets + extra
    adj_liab = current_liabilities - bills
    adjusted = adj_assets / adj_liab if adj_liab > 0 else None
    return {
        "reported_current_ratio": reported,
        "adjusted_current_assets": adj_assets,
        "adjusted_current_liabilities": adj_liab,
        "adjusted_current_ratio": adjusted,
    }
