# A factory ramp in three operating paths

This fictional case accompanies the offline calculation example. Figures use synthetic USD amounts.

```kpi
Reference price | $18.00 | Fictional mark
Year-one bear EBIT margin | −2.00% | A loss incurs zero cash operating tax
Base WACC | 10.00% | Middle discount rate
```

## Cash comes after the investment

The reference case models each year's revenue, EBIT, cash taxes, depreciation, capital expenditure and changes in working capital. The loss in the first bear year flows through to cash without an assumed tax refund.

> The reverse DCF keeps the base path's margins and investment ratios fixed while shifting annual revenue growth.

```echarts
{"id":"margin-path","caption":"EBIT margins in the three synthetic paths, in percent.","option":{"color":["#b46f42","#246283","#12766d"],"legend":{"top":0},"grid":{"top":48,"bottom":30,"left":48,"right":20},"xAxis":{"type":"category","data":["Y1","Y2","Y3","Y4","Y5"]},"yAxis":{"type":"value","axisLabel":{"formatter":"{value}%"}},"tooltip":{"trigger":"axis"},"series":[{"name":"Bear","type":"line","data":[-2,2,6,9,10]},{"name":"Base","type":"line","data":[14,16,17,18,18]},{"name":"Bull","type":"line","data":[17,20,23,24,25]}]}}
```

## Equity bridge

| Equity bridge (USD millions) | Amount |
| --- | ---: |
| Narrow net cash | -75.00 |
| Broad net cash | +25.00 |
| Minority interest | -20.00 |
| Unpaid declared dividend | -10.00 |
