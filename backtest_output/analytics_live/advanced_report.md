# Advanced Analytics Report

- Archivo: `alerts_history.csv`
- Desde (vela de señal): **2026-07-10**
- Trades cerrados: **20**
- Capital inicial: **$10,000**
- Riesgo por trade: **1.0%**
- Comision: **$1.0** | Slippage: **0.05%** por lado

## Equity Curve (con compounding)

- Capital final: **$9,571.48**
- Retorno total: **-4.29%**
- Max drawdown: **-5.22%**
- Trades en drawdown: **19/20 (95.0%)**

## Distribucion de R (sin costos)

- **n**: 20
- **mean**: -0.214
- **median**: -0.799
- **std**: 1.03
- **min**: -1.0
- **max**: 1.928
- **q05**: -1.0
- **q25**: -1.0
- **q75**: 0.622
- **q95**: 1.628
- **skew**: 1.001
- **kurtosis**: -0.534
- **winning_trades**: 6
- **losing_trades**: 14
- **expectancy**: -0.214
- **win_rate_pct**: 30.0

## Distribucion de R (con costos)

- Expectancy original: **-0.214R**
- Expectancy con costos: **-0.254R**
- Degradacion por costos: **-0.040R/trade**

## Distribucion por bucket de R

| bucket     |   n |   pct |
|:-----------|----:|------:|
| < -1.5R    |   0 |     0 |
| -1.5 a -1R |   0 |     0 |
| -1 a -0.5R |  12 |    60 |
| -0.5 a 0R  |   2 |    10 |
| 0 a 0.5R   |   0 |     0 |
| 0.5 a 1R   |   2 |    10 |
| 1 a 1.5R   |   2 |    10 |
| 1.5 a 2R   |   2 |    10 |
| 2 a 3R     |   0 |     0 |
| 3 a 5R     |   0 |     0 |
| > 5R       |   0 |     0 |

## Monte Carlo (1000 simulaciones)

- Capital final mediano: **$9,573.12**
- Capital final p05 (peor 5%): **$8,953.43**
- Capital final p95 (mejor 5%): **$10,321.67**
- Drawdown mediano: **-6.44%**
- Drawdown p95 (peor caso): **-11.36%**
- Mediana de prob. de ganar dinero: **16.8%**
- Max losses consecutivas (p95): **11**
- Max losses consecutivas peor caso: **19**

## Time Exposure

- **n_trades**: 20
- **total_days**: 137
- **avg_bars_per_trade**: 11.75
- **median_bars**: 13.0
- **max_bars**: 20
- **time_in_market_pct**: 100.0

## Veredicto cuantitativo

⛔ **Sistema NO rentable con costos reales**
