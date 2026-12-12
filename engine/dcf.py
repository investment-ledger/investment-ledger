"""Year-end cash-flow discounting and price-implied valuation helpers."""
from math import inf, isfinite, log, nextafter

STEADY_YEAR = 2035          # 历史输入省略期限时沿用的固定稳态年


def transition_years(base_year: int, steady_year: int | None = None, k: int = 3, *,
                     n_years: int | None = None) -> int:
    """过渡年数 = 稳态年 − (基准年 + k)，k = 近端预期年数（默认 3）。基准年 = E1 所在财年 − 1。"""
    if n_years is not None:
        if steady_year is not None:
            raise ValueError("滚动过渡年数与固定稳态年二选一")
        if type(n_years) is not int or n_years < 1:
            raise ValueError("滚动过渡年数须为正整数")
        return n_years
    steady_year = STEADY_YEAR if steady_year is None else steady_year
    n = steady_year - (base_year + k)
    if n < 1:
        raise ValueError(f"base_year={base_year} 太晚：稳态年 {steady_year} 前已没有过渡期")
    return n


def _check_flow_basis(flow_basis, terminal_roe):
    if flow_basis not in ("profit_proxy", "fcf"):
        raise ValueError('flow_basis must be "profit_proxy" or "fcf"')
    if flow_basis == "fcf" and terminal_roe is not None:
        raise ValueError("FCF 口径已含稳态再投资；不得再传 terminal_roe 双重扣减")


def fair_value(L: float, E, r: float, n: int, g_term: float = 0.0, *,
               terminal_roe: float | None = None, flow_basis: str = "profit_proxy") -> float:
    """正算：给定终局利润 L、近端预期 E=(E1..Ek，k=1–3)、折现率 r、过渡年数 n，返回合理市值。

    g_term = 永续增长率（默认 0）。给定稳态增量 ROE 时，终值扣除 g/ROE 对应的再投资。
    flow_basis="profit_proxy" 保留利润代理。已含稳态再投资的 flow_basis="fcf" 须省略 terminal_roe。
    永续增长率必须满足 -1 < g < r。
    k<3 用于"最后一年没有主流来源"的情形，过渡从最后一个近端年份开始。
    """
    _check_flow_basis(flow_basis, terminal_roe)
    if g_term != 0.0:
        if g_term <= -1.0 or g_term >= r:
            raise ValueError(f"永续增长 g={g_term} 必须满足 -1 < g < r={r}")
    k = len(E)
    if not 1 <= k <= 3:
        raise ValueError("近端预期需 1–3 年")
    if r <= 0:
        raise ValueError("r 必须为正")
    if terminal_roe is not None and (not isfinite(terminal_roe) or terminal_roe <= max(g_term, 0)):
        raise ValueError("稳态增量 ROE 须为有限正值且大于永续增长率")
    ek = E[-1]
    if ek <= 0 or L <= 0:
        raise ValueError("最后一个近端预期和 L 必须为正（亏损公司不适用本模型，写 n.a.）")
    pv = sum(e / (1 + r) ** (i + 1) for i, e in enumerate(E))
    g = (L / ek) ** (1.0 / n) - 1.0
    for t in range(1, n + 1):
        pv += ek * (1 + g) ** t / (1 + r) ** (k + t)
    tv = L * (1 + g_term) / (r - g_term) if g_term else L / r
    if terminal_roe is not None:
        tv *= 1 - g_term / terminal_roe
    return pv + tv / (1 + r) ** (k + n)


def _bisect(f, lo, hi, iters=200):
    """f 单调递增，求 f(x)=0。"""
    flo, fhi = f(lo), f(hi)
    if flo > 0 or fhi < 0:
        return None
    for _ in range(iters):
        mid = (lo + hi) / 2
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def implied_L(cap: float, E, r: float, base_year: int, steady_year: int | None = None,
              g_term: float = 0.0, *, terminal_roe: float | None = None, n_years: int | None = None,
              flow_basis: str = "profit_proxy"):
    """反算：市值 → 隐含终局利润 L。无解（市值低于近 3 年现值的下限）返回 None。"""
    _check_flow_basis(flow_basis, terminal_roe)
    n = transition_years(base_year, steady_year, len(E), n_years=n_years)
    hi = max(cap * r * 50, E[-1] * 1000)
    return _bisect(lambda L: fair_value(L, E, r, n, g_term, terminal_roe=terminal_roe, flow_basis=flow_basis) - cap, 1e-9, hi)


def implied_r(cap: float, E, L: float, base_year: int, steady_year: int | None = None,
              g_term: float = 0.0, *, terminal_roe: float | None = None, n_years: int | None = None,
              flow_basis: str = "profit_proxy"):
    """给定一个 L 锚（公司计划、目标价隐含 L 等），反推市场在用的折现率。"""
    _check_flow_basis(flow_basis, terminal_roe)
    n = transition_years(base_year, steady_year, len(E), n_years=n_years)
    # fair_value 随 r 递减，所以对 -f 二分
    lo = max(0.001, nextafter(g_term, inf))
    if lo >= 1:
        return None
    return _bisect(lambda r: cap - fair_value(L, E, r, n, g_term, terminal_roe=terminal_roe, flow_basis=flow_basis), lo, 1.0)


def implied_L_at_price(price: float, shares_b, E, r: float, base_year: int,
                       steady_year: int | None = None, per_share: bool = False,
                       g_term: float = 0.0, *, terminal_roe: float | None = None,
                       n_years: int | None = None, flow_basis: str = "profit_proxy"):
    """由股价反算隐含终局利润 L（不经过外部市值，可复算）。

    存在的理由：报告中常出现「按目标价反算 L」，但 **L 与股价不是线性关系**——
    近端 E 固定、过渡期起点固定时，L 上升会同时抬高过渡期增长路径，
    价格→L 是凹函数，其反函数 **L(price) 是凸函数**（复算二阶差分为正）；
    线性缩放（L0 × p1/p0）会系统性低估高价位对应的 L。
    根据 per_share 选择一致的总额或每股口径。
    - per_share=False（默认，绝对利润口径）：cap = price × shares_b，
      E 与 L 都是总额，shares_b 须用相同数量级。
    - per_share=True（每股口径）：cap = price 本身（每股市值），
      E 与 L 都是每股值，shares_b 可省但建议传入以便回算总市值。

    返回：dict(L, cap, k, n, price, shares_b, per_share)。
    """
    _check_flow_basis(flow_basis, terminal_roe)
    if price <= 0 or (shares_b is not None and shares_b <= 0):
        raise ValueError("价格和已提供的股数须为正")
    if per_share:
        cap = price
    else:
        if shares_b is None:
            raise ValueError("绝对利润口径下 implied_L_at_price 需要正数 shares_b；"
                             "每股口径请传 per_share=True")
        cap = price * shares_b
    n = transition_years(base_year, steady_year, len(E), n_years=n_years)
    L = implied_L(cap, E, r, base_year, g_term=g_term, terminal_roe=terminal_roe, n_years=n,
                  flow_basis=flow_basis)
    return {"L": L, "cap": cap, "k": len(E), "n": n, "price": price,
            "shares_b": shares_b, "per_share": per_share, "g_term": g_term}


def linear_scale_gap(price0: float, L0: float, price1: float, shares_b, E, r: float,
                     base_year: int, steady_year: int = STEADY_YEAR,
                     per_share: bool = False) -> dict:
    """量化「线性缩放」的错误幅度，供测试与文档使用。

    返回 linear（线性估计）、exact（真反算）、err（相对误差，正数=线性高估）。
    """
    linear = L0 * price1 / price0
    exact = implied_L_at_price(price1, shares_b, E, r, base_year, steady_year,
                               per_share=per_share)["L"]
    return {"linear": linear, "exact": exact,
            "err": (linear - exact) / exact if exact else None}


def breakeven_dr(cap_before: float, cap_after: float, E, r: float, base_year: int,
                 steady_year: int = STEADY_YEAR):
    """盈亏平衡 Δr：保持前一时点的 L 不变，r 要变多少才能解释新市值。返回 (L_before, Δr)。"""
    L0 = implied_L(cap_before, E, r, base_year, steady_year)
    r1 = implied_r(cap_after, E, L0, base_year, steady_year)
    return L0, (None if r1 is None else r1 - r)


def years_sensitivity(cap: float, E, r: float, years=(3, 5, 8, 10, 13)):
    """过渡年数敏感区间：直接指定过渡年数 n（不经稳态年换算），返回 {n: L}。"""
    out = {}
    for n in years:
        hi = max(cap * r * 50, E[-1] * 1000)
        out[n] = _bisect(lambda L: fair_value(L, E, r, n) - cap, 1e-9, hi)
    return out


# ---------------- 天花板倍数 m × 折现率 r ----------------

def ceiling_value(m: float, r: float, n: int = 10, e0: float = 1.0) -> float:
    """讲义模型：当前利润 e0，n 年等比长到 m 倍，之后永续不变。返回合理市值。"""
    g = m ** (1.0 / n) - 1.0
    pv = sum(e0 * (1 + g) ** t / (1 + r) ** t for t in range(1, n + 1))
    return pv + (e0 * m / r) / (1 + r) ** n


def ceiling_pe(m: float, r: float, n: int = 10) -> float:
    """动态 PE（除以下一年利润）。"""
    g = m ** (1.0 / n) - 1.0
    return ceiling_value(m, r, n) / (1 + g)


def implied_m(cap: float, e0: float, r: float, n: int = 10):
    """给定市值与当前利润 E0，反算天花板倍数 m（终局 = m × E0）。E0≤0 返回 None。"""
    if e0 <= 0 or cap <= 0 or r <= 0:
        return None
    hi = max(1e4, cap / e0 * r * 50)
    return _bisect(lambda m: ceiling_value(m, r, n, e0) - cap, 1e-6, hi)


# ---------------- 归因 ----------------

def attribution(cap0: float, E0, base0: int, cap1: float, E1, base1: int, r: float,
                steady_year: int | None = None, *, n_years: int | None = None):
    """Hold the discount rate, terminal assumptions and fiscal years fixed.

    Replace the old profit estimates with the new ones at the old implied L.
    The remainder may reflect discount rates, terminal expectations or other
    information. The caller must establish snapshot comparability.
    """
    if base0 != base1:
        raise ValueError("预测财年滚动，不能把时间移位记为盈利预期修正")
    if len(E0) != len(E1):
        raise ValueError("两个时点的近端预期年数不同，不能直接归因")
    if not all(isfinite(x) and x > 0 for x in (cap0, cap1, r)):
        raise ValueError("归因要求正且有限的估值基数和折现率")
    if not all(isfinite(x) for x in (*E0, *E1)):
        raise ValueError("归因要求有限的盈利预期")
    n = transition_years(base0, steady_year, len(E0), n_years=n_years)
    L0 = implied_L(cap0, E0, r, base0, n_years=n)
    L1 = implied_L(cap1, E1, r, base1, n_years=n)
    if L0 is None or L1 is None:
        raise ValueError("至少一个时点的固定假设估值无解")
    cap_E = fair_value(L0, E1, r, n)
    if not isfinite(cap_E) or cap_E <= 0:
        raise ValueError("仅替换近端预期的估值基数须为正且有限")
    total = log(cap1 / cap0)
    e_part = log(cap_E / cap0)
    l_part = log(cap1 / cap_E)
    # Alternative counterfactual: hold terminal profit / last forecast fixed.
    try:
        cap_parallel = fair_value(L0 * (E1[-1] / E0[-1]), E1, r, n)
    except (ValueError, OverflowError):
        cap_parallel = 0
    parallel_available = isfinite(cap_parallel) and cap_parallel > 0
    return {
        "L0": L0, "L1": L1, "cap_E_only": cap_E,
        "ln_total": total, "ln_earnings": e_part, "ln_residual": l_part,
        "ln_earnings_parallel": log(cap_parallel / cap0) if parallel_available else None,
        "ln_residual_parallel": log(cap1 / cap_parallel) if parallel_available else None,
        "discount_rate": r, "terminal_growth": 0.0, "steady_year": base0 + len(E0) + n,
        "share_earnings": e_part / total if total else None,
        "share_residual": l_part / total if total else None,
        # Legacy machine keys only. User-facing output uses the residual's scope.
        "ln_narrative": l_part,
        "share_narrative": l_part / total if total else None,
    }


def implied_g_from_fcf0(fcf0, equity_value, cost_of_equity):
    """Gordon model using current sustainable FCFE0 (not forward FCFE1).

    Caller must align FCFE and equity value; OCF-capex is not automatically FCFE.
    Non-positive FCFE0 / price do not identify a regular stable-growth solution.
    """
    from math import isfinite
    vals = (fcf0, equity_value, cost_of_equity)
    if not all(isinstance(x, (int, float)) and isfinite(x) for x in vals):
        raise ValueError("finite FCFE0/equity_value/cost_of_equity required")
    if fcf0 <= 0 or equity_value <= 0 or cost_of_equity <= 0:
        raise ValueError("positive FCFE0/equity value/cost of equity required")
    yield0 = fcf0 / equity_value
    return (cost_of_equity - yield0) / (1 + yield0)



def terminal_terms(rate, growth, roic):
    """Compute the terminal cash retention fraction and capitalization rate."""
    if not 0 <= growth < rate < 1 or not growth < roic <= 1:
        raise ValueError("require 0 <= terminal growth < WACC < 1 and growth < terminal ROIC <= 1")
    return 1 - growth / roic, rate - growth


def enterprise_value(cash_flows, final_nopat, rate, growth, roic):
    """Return the present values of the forecast and the reinvestment-adjusted terminal stream."""
    if not cash_flows or final_nopat <= 0:
        raise ValueError("DCF requires forecast cash flows and positive final NOPAT")
    retention, spread = terminal_terms(rate, growth, roic)
    forecast = sum(cash / (1 + rate) ** year for year, cash in enumerate(cash_flows, 1))
    terminal = final_nopat * (1 + growth) * retention / spread / (1 + rate) ** len(cash_flows)
    return forecast, terminal
