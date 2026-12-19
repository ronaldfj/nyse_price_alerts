# Advanced Analytics Report

- Archivo: `backtest_output/backtest_trades.csv`
- Trades cerrados: **131**
- Capital inicial: **$10,000**
- Riesgo por trade: **1.0%**
- Comision: **$1.0** | Slippage: **0.05%** por lado

## Equity Curve (con compounding)

- Capital final: **$14,284.11**
- Retorno total: **+42.84%**
- Max drawdown: **-14.36%**
- Trades en drawdown: **100/131 (76.3%)**

## Distribucion de R (sin costos)

- **n**: 131
- **mean**: 0.284
- **median**: -0.252
- **std**: 1.519
- **min**: -4.124
- **max**: 4.272
- **q05**: -1.119
- **q25**: -1.0
- **q75**: 1.621
- **q95**: 2.754
- **skew**: 0.35
- **kurtosis**: -0.583
- **winning_trades**: 61
- **losing_trades**: 70
- **expectancy**: 0.284
- **win_rate_pct**: 46.56

## Distribucion de R (con costos)

- Expectancy original: **0.284R**
- Expectancy con costos: **0.241R**
- Degradacion por costos: **-0.043R/trade**

## Distribucion por bucket de R

| bucket     |   n |   pct |
|:-----------|----:|------:|
| < -1.5R    |   3 |   2.3 |
| -1.5 a -1R |   8 |   6.1 |
| -1 a -0.5R |  50 |  38.2 |
| -0.5 a 0R  |   9 |   6.9 |
| 0 a 0.5R   |   4 |   3.1 |
| 0.5 a 1R   |   6 |   4.6 |
| 1 a 1.5R   |  14 |  10.7 |
| 1.5 a 2R   |  17 |  13   |
| 2 a 3R     |  15 |  11.5 |
| 3 a 5R     |   5 |   3.8 |
| > 5R       |   0 |   0   |

## Monte Carlo (2000 simulaciones)

- Capital final mediano: **$14,131.38**
- Capital final p05 (peor 5%): **$10,743.13**
- Capital final p95 (mejor 5%): **$18,583.51**
- Drawdown mediano: **-9.18%**
- Drawdown p95 (peor caso): **-16.60%**
- Mediana de prob. de ganar dinero: **98.4%**
- Max losses consecutivas (p95): **11**
- Max losses consecutivas peor caso: **19**

## Rolling Metrics (ventana=30 trades)

- Sharpe rolling promedio: **0.189**
- Sharpe rolling min: **-0.330**
- Sharpe rolling max: **0.695**
- Mean R primera mitad: **0.018R**
- Mean R segunda mitad: **0.592R**
- Edge degradation: **+0.574R**

## Time Exposure

- **n_trades**: 131
- **total_days**: 1062
- **avg_bars_per_trade**: 10.09
- **median_bars**: 9.0
- **max_bars**: 20
- **time_in_market_pct**: 100.0

## Veredicto cuantitativo

✅ **Sistema con edge robusto** — preserva expectancy bajo costos

✅ **Edge fortaleciendose** — segunda mitad rinde mas que la primera