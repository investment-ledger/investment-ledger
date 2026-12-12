"""Single-input operating valuations and financial dissection."""
from datetime import date
from decimal import Decimal

from . import finmetrics, valuation
from .units import number

ROLES = ('bear', 'base', 'bull')
DRIVERS = {
    'rev_growth': 'revenue_growth', 'ebit_margin': 'ebit_margin',
    'capex_ratio': 'capex_to_revenue', 'tax_rate': 'cash_tax_rate',
    'dep_ratio': 'depreciation_to_revenue', 'nwc_ratio': 'incremental_nwc_to_incremental_revenue',
}
PROBABILITIES = [Decimal(i) / 100 for i in range(30, 71, 10)]
METRICS = {name: getattr(finmetrics, name) for name in (
    'incremental_gm', 'roic', 'dupont_roe', 'fcf_denoise', 'eps_bridge', 'capex_all_in',
    'dso', 'margin_of_safety', 'dividend_yield', 'working_capital_cycle', 'adjusted_liquidity',
    'pct_change', 'fcf', 'dilution',
)}


def metric_inputs(value):
    """Keep precision and nulls when invoking existing formulas."""
    if isinstance(value, dict):
        return {key: metric_inputs(item) for key, item in value.items()}
    if isinstance(value, list):
        return [metric_inputs(item) for item in value]
    if value is None:
        return None
    return number(value, 'metric argument')


def _financials(snapshot, price, shares):
    from inspect import signature

    results = {}
    for name in ('incremental_gm', 'roic', 'dupont_roe', 'fcf_denoise',
                 'working_capital_cycle', 'adjusted_liquidity'):
        formula = METRICS[name]
        results[name] = formula(**{key: snapshot.get(key) for key in signature(formula).parameters})
    dividends_per_share = snapshot.get('dividends_per_share')
    dividends = snapshot.get('dividends')
    if dividends_per_share is None and dividends is not None:
        dividends_per_share = dividends / shares
    results['dividend_yield'] = finmetrics.dividend_yield(dividends_per_share, price)
    return results


def _sanity_checks(params, paths, operations, bases, financials, snapshot):
    warnings = []
    checks = {}
    base_y1 = operations['base']['forecasts'][0]
    y1_g = paths['base'][0]['revenue_growth']
    implied_y0_nopat = base_y1['nopat'] / (1 + y1_g)
    nopat_gap = (params['base_nopat'] - implied_y0_nopat) / implied_y0_nopat if implied_y0_nopat > 0 else Decimal(0)
    y1_conv = base_y1['full_year_fcff'] / base_y1['nopat'] if base_y1['nopat'] > 0 else None
    checks['base_alignment'] = {
        'base_nopat': params['base_nopat'],
        'forward_y1_nopat': base_y1['nopat'],
        'implied_y0_nopat': implied_y0_nopat,
        'nopat_gap_pct': nopat_gap,
        'reverse_cash_conversion': params['cash_conversion'],
        'forward_y1_cash_conversion': y1_conv,
    }
    if params['base_nopat'] > 0 and implied_y0_nopat > 0 and abs(nopat_gap) > Decimal('0.05'):
        warnings.append(
            f"反算起点 base_nopat（{params['base_nopat']:.2f}）与正向基准隐含基期 NOPAT"
            f"（{implied_y0_nopat:.2f}）偏离 {nopat_gap:.1%}，可能扭曲平滑反算的现价隐含增速。"
        )
    if params['cash_conversion'] > 0 and y1_conv is not None and abs(params['cash_conversion'] - y1_conv) > Decimal('0.05'):
        warnings.append(
            f"平滑反算现金转换率（{params['cash_conversion']:.1%}）与正向基准首年转换率"
            f"（{y1_conv:.1%}）偏离超 5 个百分点，重投入或周期拐点公司请优先采用路径对齐反算（path_implied_growth_matrix）。"
        )
    # Terminal continuity & terminal value concentration check
    base_op = operations['base']
    yn = base_op['forecasts'][-1]
    yn_conv = yn['full_year_fcff'] / yn['nopat'] if yn['nopat'] > 0 else None
    term_conv = Decimal(1) - params['terminal_growth'] / params['terminal_roic']
    tv_share = base_op['terminal_value_share']
    checks['terminal_continuity'] = {
        'final_explicit_cash_conversion': yn_conv,
        'terminal_cash_conversion': term_conv,
        'terminal_value_share': tv_share,
    }
    if yn_conv is not None and abs(term_conv - yn_conv) > Decimal('0.25'):
        warnings.append(
            f"终值衔接断层：基准末年显性期现金转换率（{yn_conv:.1%}）与永续期转换率"
            f"（{term_conv:.1%}，即 1-g/ROIC）相差 {(term_conv - yn_conv):+.1%}，请核对末年资本开支与稳态假设。"
        )
    if tv_share is not None and tv_share > Decimal('1.00'):
        warnings.append(
            f"基准情景终值占企业价值达 {tv_share:.1%}（超过 100%），表明显性期累计自由现金流现值为负，估值高度依赖终局稳态假设。"
        )
    elif tv_share is not None and tv_share > Decimal('0.80'):
        warnings.append(
            f"基准情景终值占企业价值高达 {tv_share:.1%}（>80%），建议拉长显性预测期或强化终值敏感性说明。"
        )
    # Zero-equity wipeout check
    wiped = []
    for bridge in ('narrow', 'broad'):
        for role in ROLES:
            row = bases['cum_dividend'][bridge]['scenarios'][role]
            if row['unfloored_equity_value'] < 0:
                wiped.append(f"{bridge}.{role}（未归零权益 {row['unfloored_equity_value']:.2f}）")
    if wiped:
        checks['equity_zero_floor_triggered'] = wiped
        warnings.append(
            f"触发股权归零下限：{', '.join(wiped)} 企业价值不足以覆盖净债务与优先索取权，已按有限责任归零，存在显著杠杆风险。"
        )
    # Loss-year zero cash tax check
    loss_years = [f"{role}.Y{row['year']}" for role in ROLES
                  for row in operations[role]['forecasts'] if row.get('loss_tax_zeroed')]
    if loss_years:
        checks['loss_years_tax_zeroed'] = loss_years
        warnings.append(
            f"亏损年份（{', '.join(loss_years[:6])}）经营所得税已按 0 下限处理（不虚构当期现金退税，亦未计入递延亏损抵税 NOL）。"
        )
    # Shrinking / micro-change revenue incremental_gm warning
    rev, rev_prior = snapshot.get('revenue'), snapshot.get('revenue_prior')
    if rev is not None and rev_prior is not None and rev_prior > 0:
        rev_chg = (rev - rev_prior) / rev_prior
        if rev < rev_prior or abs(rev_chg) < Decimal('0.01'):
            warnings.append(
                f"本期营收较基期变动仅 {rev_chg:+.2%}（负增长或近零变动），增量毛利率分母极小或为负，极易数值失真，切勿当作正常边际毛利率解读。"
            )
    wcc = (financials or {}).get('working_capital_cycle') or {}
    ccc = wcc.get('ccc')
    if ccc is not None and ccc < 0:
        pos_roles = [role for role in ('bear', 'base')
                     if any(r['incremental_nwc_to_incremental_revenue'] > 0 for r in paths[role])]
        if pos_roles:
            warnings.append(
                f"历史现金转换周期为负（CCC {ccc:.1f} 天），但 {'/'.join(pos_roles)} 情景设置了正营运资本占用"
                "（nwc_ratio > 0），可能人为压低自由现金流与悲观估值。"
            )
    for role in ('bear', 'base'):
        r0 = paths[role][0]
        if r0['revenue_growth'] < Decimal('0.04') and r0['capex_to_revenue'] > r0['depreciation_to_revenue']:
            warnings.append(
                f"{role} 情景低速增长（{r0['revenue_growth']:.1%}）却设定 CapEx/收入（{r0['capex_to_revenue']:.1%}）"
                f"高于折旧/收入（{r0['depreciation_to_revenue']:.1%}），请核对产能利用率与扩张必要性。"
            )
    dps = snapshot.get('dividends_per_share')
    if dps is None and snapshot.get('dividends') is not None:
        dps = snapshot['dividends'] / params['shares']
    div_yield = (financials or {}).get('dividend_yield')
    if dps is not None and dps > 0 and div_yield is not None and div_yield >= Decimal('0.03'):
        tiers = {f'{y:.1%}': dps / Decimal(str(y)) for y in (0.04, 0.045, 0.05, 0.055)}
        broad_bear = bases['cum_dividend']['broad']['scenarios']['bear']['value_per_share']
        bear_yield = dps / broad_bear if broad_bear > 0 else None
        checks['dividend_floor'] = {
            'dps': dps, 'current_yield': div_yield,
            'implied_price_by_yield': tiers,
            'broad_bear_implied_yield': bear_yield,
        }
        if bear_yield is not None and bear_yield > Decimal('0.06'):
            warnings.append(
                f"广义悲观估值（{broad_bear:.2f}）隐含股息率高达 {bear_yield:.2%}，"
                f"显著低于 4.5%–5.0% 股息率支撑区间（{tiers['5.0%']:.2f}–{tiers['4.5%']:.2f}），"
                "二元赔率可能被极端悲观端过度压低。"
            )
    return checks, warnings


def _rates(scenario, years, role):
    if not isinstance(scenario, dict) or scenario.keys() != DRIVERS.keys():
        raise ValueError(f'{role}: scenario must supply {", ".join(DRIVERS)}')
    by_driver = {}
    for key, field in DRIVERS.items():
        raw = scenario[key]
        values = raw if isinstance(raw, list) else [raw] * years
        if len(values) != years:
            raise ValueError(f'{role}.{key}: expected {years} annual rates')
        by_driver[field] = [number(value, f'{role}.{key}') for value in values]
    annual = [dict(zip(by_driver, values)) for values in zip(*by_driver.values())]
    for rates in annual:
        if (rates['revenue_growth'] <= -1 or not 0 <= rates['cash_tax_rate'] < 1
                or min(rates['capex_to_revenue'], rates['depreciation_to_revenue']) < 0):
            raise ValueError(f'{role}: invalid revenue growth, tax, capex or depreciation rate')
    if annual[-1]['ebit_margin'] <= 0:
        raise ValueError(f'{role}: terminal EBIT margin must be positive for a going concern')
    return annual


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} required")
    return value


def json_numbers(value):
    """Convert Decimal results to finite JSON numbers at the public output boundary."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (list, tuple)):
        return [json_numbers(child) for child in value]
    if isinstance(value, dict):
        return {key: json_numbers(child) for key, child in value.items()}
    return value


def _operating_cash_flow(previous_revenue, rates):
    revenue = previous_revenue * (1 + rates['revenue_growth'])
    ebit = revenue * rates['ebit_margin']
    taxes = max(Decimal(0), ebit * rates['cash_tax_rate'])
    nopat = ebit - taxes
    depreciation = revenue * rates['depreciation_to_revenue']
    capex = revenue * rates['capex_to_revenue']
    delta_nwc = (revenue - previous_revenue) * rates['incremental_nwc_to_incremental_revenue']
    return dict(revenue=revenue, ebit=ebit, operating_tax=taxes, nopat=nopat,
                depreciation=depreciation, capex=capex, change_in_operating_nwc=delta_nwc,
                full_year_fcff=nopat + depreciation - capex - delta_nwc,
                loss_tax_zeroed=ebit < 0 and rates['cash_tax_rate'] > 0)


def _operating_value(starting_revenue, annual_rates, discount_rate, growth, roic):
    revenue = starting_revenue
    forecasts = []
    for year, rates in enumerate(annual_rates, 1):
        row = _operating_cash_flow(revenue, rates)
        revenue = row['revenue']
        row.update(year=year, pv_fcff=row['full_year_fcff'] / (1 + discount_rate) ** year)
        forecasts.append(row)
    terminal_rates = annual_rates[-1]
    terminal_nopat = forecasts[-1]['nopat'] * (1 + growth)
    reinvestment = growth / roic
    terminal_value = terminal_nopat * (1 - reinvestment) / (discount_rate - growth)
    terminal_pv = terminal_value / (1 + discount_rate) ** len(forecasts)
    enterprise_value = sum(row['pv_fcff'] for row in forecasts) + terminal_pv
    return dict(enterprise_value=enterprise_value, forecasts=forecasts, discount_rate=discount_rate,
                terminal_ebit_margin=terminal_rates['ebit_margin'], steady_state_profit=terminal_nopat,
                terminal_fcff=terminal_nopat * (1 - reinvestment), terminal_value_pv=terminal_pv,
                terminal_value_share=terminal_pv / enterprise_value if enterprise_value > 0 else None)


def _solve_path_implied_growth(starting_revenue, base_path, base_nopat, target_ev, discount_rates, growth, roic):
    """Reverse DCF aligned to the base scenario's exact margin/CapEx/D&A/NWC trajectory."""
    years = len(base_path)
    min_g = min(row['revenue_growth'] for row in base_path)
    lo_bound = max(Decimal('-0.80'), (-1 - min_g) * Decimal('0.999'))
    rows = []

    def eval_shift(delta, rate):
        shifted = [{**r, 'revenue_growth': r['revenue_growth'] + delta} for r in base_path]
        return _operating_value(starting_revenue, shifted, rate, growth, roic)

    for i, rate in enumerate(discount_rates, 1):
        lo = lo_bound
        hi = Decimal('1.00')
        ev_lo = eval_shift(lo, rate)['enterprise_value']
        ev_hi = eval_shift(hi, rate)['enterprise_value']
        while ev_hi < target_ev and hi < Decimal('4.00'):
            hi *= 2
            ev_hi = eval_shift(hi, rate)['enterprise_value']
        if ev_lo > target_ev or ev_hi < target_ev or ev_hi <= ev_lo:
            rows.append(dict(id=f'p{i}', discount_rate=rate, status='not_bracketed',
                             delta_rev_growth=None, implied_revenue_cagr=None,
                             implied_nopat_cagr=None, implied_y1_to_yn_nopat_cagr=None,
                             horizon_nopat=None, steady_state_profit=None, terminal_value_share=None))
            continue
        left, right = lo, hi
        for _ in range(100):
            mid = (left + right) / 2
            if eval_shift(mid, rate)['enterprise_value'] < target_ev:
                left = mid
            else:
                right = mid
        delta = (left + right) / 2
        op = eval_shift(delta, rate)
        ev = op['enterprise_value']
        rel_err = (ev - target_ev) / target_ev
        if abs(rel_err) > Decimal('1e-6'):
            rows.append(dict(id=f'p{i}', discount_rate=rate, status='backcheck_failed',
                             delta_rev_growth=None, implied_revenue_cagr=None,
                             implied_nopat_cagr=None, implied_y1_to_yn_nopat_cagr=None,
                             horizon_nopat=None, steady_state_profit=None, terminal_value_share=None))
            continue
        y1_nopat = op['forecasts'][0]['nopat']
        yn_nopat = op['forecasts'][-1]['nopat']
        yn_rev = op['forecasts'][-1]['revenue']
        rev_cagr = (yn_rev / starting_revenue) ** (Decimal(1) / years) - 1
        y1_yn_cagr = ((yn_nopat / y1_nopat) ** (Decimal(1) / (years - 1)) - 1
                      if years > 1 and y1_nopat > 0 and yn_nopat > 0 else None)
        nopat_cagr = ((yn_nopat / base_nopat) ** (Decimal(1) / years) - 1
                      if base_nopat > 0 and yn_nopat > 0 else None)
        rows.append(dict(
            id=f'p{i}', discount_rate=rate, status='ready',
            delta_rev_growth=delta, implied_revenue_cagr=rev_cagr,
            implied_nopat_cagr=nopat_cagr, implied_y1_to_yn_nopat_cagr=y1_yn_cagr,
            horizon_nopat=yn_nopat, steady_state_profit=op['steady_state_profit'],
            terminal_value_share=op['terminal_value_share'], backcheck_relative_error=rel_err,
        ))
    return rows


def _sensitivity_matrix(starting_revenue, paths, rates, growth, roic, narrow, broad, minority, dividends, shares):
    def per_share(ev, cash, ex_dividend):
        bridge = cash - minority - dividends
        claim = Decimal(0) if ex_dividend else dividends
        return (max(Decimal(0), ev + bridge) + claim) / shares

    by_discount_rate = []
    for rate in rates:
        ops = {role: _operating_value(starting_revenue, paths[role], rate, growth, roic) for role in ROLES}
        by_discount_rate.append(dict(
            discount_rate=rate,
            narrow_cum={role: per_share(ops[role]['enterprise_value'], narrow, False) for role in ROLES},
            broad_cum={role: per_share(ops[role]['enterprise_value'], broad, False) for role in ROLES},
            narrow_ex={role: per_share(ops[role]['enterprise_value'], narrow, True) for role in ROLES},
            broad_ex={role: per_share(ops[role]['enterprise_value'], broad, True) for role in ROLES},
        ))

    step = Decimal('0.01')
    cap = min(rates[0], roic)
    room_below, room_above = growth, cap - growth
    if room_below < step and room_above >= room_below:
        step = min(step, room_above / 3)
        g_grid = [growth, growth + step, growth + 2 * step]
    elif room_above <= step:
        step = min(step, room_below / 2)
        g_grid = [growth - 2 * step, growth - step, growth]
    else:
        g_grid = [growth - step, growth, growth + step]
    labels = [f'{g:.2%}' for g in g_grid]
    if len(set(labels)) < 3:
        labels = [format(g * 100, 'f') + '%' for g in g_grid]
    wacc_by_g = []
    for rate in rates:
        row_narrow, row_broad = {}, {}
        for tg, key in zip(g_grid, labels):
            ev = _operating_value(starting_revenue, paths['base'], rate, tg, roic)['enterprise_value']
            row_narrow[key] = per_share(ev, narrow, False)
            row_broad[key] = per_share(ev, broad, False)
        wacc_by_g.append(dict(discount_rate=rate, narrow_cum=row_narrow, broad_cum=row_broad))
    return dict(terminal_growth_grid=g_grid, by_discount_rate=by_discount_rate,
                base_wacc_by_terminal_growth=wacc_by_g)


def _payoff(operations, cash, cap, shares, minority, attached_dividend, *, ex_dividend):
    bridge = cash - minority - attached_dividend
    dividend_claim = Decimal(0) if ex_dividend else attached_dividend
    # Floor the residual common equity, then restore the attached distribution.
    raw_residuals = {role: row['enterprise_value'] + bridge for role, row in operations.items()}
    amounts = {role: max(Decimal(0), residual) + dividend_claim for role, residual in raw_residuals.items()}
    result = valuation.scenario_payoff(amounts, cap, shares, PROBABILITIES, allow_ties=True)
    for role, scenario in result['scenarios'].items():
        scenario['common_equity_value'] = scenario.pop('equity_value')
        scenario['unfloored_equity_value'] = raw_residuals[role] + dividend_claim
    result['equity_adjustment'] = bridge + dividend_claim
    del result['bands']
    result['margin_of_safety_bands'] = (
        valuation.margin_of_safety_bands(amounts, cap, shares, allow_ties=True)
        if amounts['bear'] < amounts['bull'] else []
    )
    return result


def calculate(spec):
    if not isinstance(spec, dict):
        raise ValueError('calc input must be a JSON object')
    ticker = _text(spec.get('ticker'), 'ticker')
    currency = _text(spec.get('currency'), 'currency').upper()
    if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
        raise ValueError('currency must use a three-letter ISO code')
    raw_date = _text(spec.get('as_of'), 'as_of')
    as_of = date.fromisoformat(raw_date)
    if as_of.isoformat() != raw_date:
        raise ValueError('as_of must use YYYY-MM-DD')

    keys = ('price', 'shares', 'net_cash_narrow', 'net_cash_broad', 'minority_interest',
            'declared_unpaid_dividend', 'base_nopat', 'terminal_growth', 'terminal_roic', 'cash_conversion')
    params = {key: number(spec.get(key), key) for key in keys}
    price, shares = params['price'], params['shares']
    narrow, broad = params['net_cash_narrow'], params['net_cash_broad']
    minority, dividends = params['minority_interest'], params['declared_unpaid_dividend']
    nopat, growth, roic = params['base_nopat'], params['terminal_growth'], params['terminal_roic']
    cap = price * shares
    scale = number(spec.get('unit_scale', 1), 'unit_scale')
    if min(price, shares, scale, roic) <= 0:
        raise ValueError('price, shares, unit_scale and terminal_roic must be positive')
    if broad < narrow or minority < 0 or not 0 <= dividends < cap:
        raise ValueError('require broad cash >= narrow cash, nonnegative minority interest and 0 <= dividend < market cap')

    years = spec.get('horizon_years', 5)
    if type(years) is not int or not 5 <= years <= 10:
        raise ValueError('horizon_years must be an integer from 5 to 10')
    raw_rates = spec.get('discount_rates')
    if not isinstance(raw_rates, list):
        raise ValueError('discount_rates must be an array')
    rates = [number(rate, 'discount rate') for rate in raw_rates]
    if len(rates) != 3 or sorted(set(rates)) != rates or not 0 <= growth < rates[0] < rates[-1] < 1 or roic <= growth:
        raise ValueError('require three increasing discount rates above terminal_growth, and terminal_roic above growth')

    scenarios = spec.get('scenarios')
    if not isinstance(scenarios, dict) or set(scenarios) != set(ROLES):
        raise ValueError('scenarios must contain bear, base and bull')
    paths = {role: _rates(scenarios[role], years, role) for role in ROLES}
    raw_financials = spec.get('financials')
    if raw_financials is not None and not isinstance(raw_financials, dict):
        raise ValueError('financials must be an object')
    snapshot = metric_inputs(raw_financials or {})
    starting_revenue = spec.get('base_revenue', snapshot.get('revenue'))
    revenue_basis = 'base_revenue' if 'base_revenue' in spec else 'financials.revenue'
    if starting_revenue is None:
        initial = paths['base'][0]
        denom = initial['ebit_margin'] * (1 - initial['cash_tax_rate'])
        if denom <= 0:
            raise ValueError('base_revenue required if the base scenario starts with a nonpositive EBIT margin')
        starting_revenue = nopat / denom
        revenue_basis = 'implied_from_base_nopat_and_first_year_base_rates'
    starting_revenue = number(starting_revenue, 'base_revenue')
    if starting_revenue <= 0:
        raise ValueError('base revenue must be positive')
    operations = {role: _operating_value(starting_revenue, paths[role], rates[1], growth, roic) for role in ROLES}

    if not operations['bear']['enterprise_value'] < operations['base']['enterprise_value'] < operations['bull']['enterprise_value']:
        raise ValueError('scenario enterprise values must increase from bear to base to bull')
    bases = {}
    for key, deduction in (('cum_dividend', Decimal(0)), ('ex_dividend', dividends)):
        adjusted_cap = cap - deduction
        bases[key] = dict(
            price=adjusted_cap / shares, market_cap=adjusted_cap,
            narrow=_payoff(operations, narrow, adjusted_cap, shares, minority, dividends,
                           ex_dividend=key == 'ex_dividend'),
            broad=_payoff(operations, broad, adjusted_cap, shares, minority, dividends,
                          ex_dividend=key == 'ex_dividend'),
        )

    matrix = dict(horizon_years=years, cash_conversion=params['cash_conversion'])
    path_matrix = dict(horizon_years=years, method='base_path_revenue_growth_shift')
    for label, cash, field in (('narrow', narrow, 'rows'), ('broad', broad, 'broad_rows')):
        bridge = cash - minority
        target_ev = cap - bridge
        matrix[f'{label}_enterprise_value_target'] = target_ev
        path_matrix[f'{label}_enterprise_value_target'] = target_ev
        if cap <= bridge:
            matrix[field] = []
            matrix[f'{label}_status'] = 'nonpositive_enterprise_value'
            path_matrix[field] = []
            path_matrix[f'{label}_status'] = 'nonpositive_enterprise_value'
        else:
            if nopat <= 0 or params['cash_conversion'] <= 0:
                matrix[field] = []
                matrix[f'{label}_status'] = 'nonpositive_base_or_conversion'
            else:
                matrix[field] = valuation.solve_implied_profit_growth(
                    cap, bridge, nopat, params['cash_conversion'], years, rates, growth, roic,
                )
                matrix[f'{label}_status'] = 'ready'
            prows = _solve_path_implied_growth(
                starting_revenue, paths['base'], nopat, target_ev, rates, growth, roic,
            )
            path_matrix[field] = prows
            path_matrix[f'{label}_status'] = ('ready' if all(r['status'] == 'ready' for r in prows)
                                              else 'partial_or_unbracketed')
    sensitivity = _sensitivity_matrix(
        starting_revenue, paths, rates, growth, roic, narrow, broad, minority, dividends, shares,
    )
    financials = _financials(snapshot, price, shares) if raw_financials is not None else None
    sanity_checks, warnings = _sanity_checks(params, paths, operations, bases, financials, snapshot)
    return json_numbers(dict(
        schema_version=1, ticker=ticker, currency=currency, as_of=as_of.isoformat(),
        **params, unit_scale=scale, market_cap=cap, dividend_per_share=dividends / shares,
        base_revenue=starting_revenue, base_revenue_basis=revenue_basis, horizon_years=years,
        discount_rates=rates, operating_valuations=operations, bases=bases,
        implied_growth_matrix=matrix, path_implied_growth_matrix=path_matrix,
        sensitivity_matrix=sensitivity, financials=financials,
        sanity_checks=sanity_checks, warnings=warnings,
    ))
