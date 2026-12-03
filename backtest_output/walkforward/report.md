# Walk-forward / Out-of-sample — Stock Sentinel v2.13

Generado: 2026-12-03 06:52 · histórico evaluado desde 2010-01-01 · params de producción (`stocks-alert.yml`) · R neto de costos ($1 RT + 0.05%/lado)

## A. Params congelados v2.13

| Periodo | n | R medio | IC95 bootstrap | P(media≤0) | % R>0 | Max DD (R) |
|---|---|---|---|---|---|---|
| **Holdout** (< 2023-11-25, nunca usado para calibrar) | 723 | +0.049 | [-0.058, +0.157] | 0.175 | 43% | -28.7 |
| Calibración (2023-11-25 → 2026-07-10) | 124 | +0.400 | [+0.130, +0.673] | 0.003 | 50% | -10.8 |
| Post 2026-07-10 (periodo en vivo) | 15 | -0.218 | [-0.983, +0.483] | 0.703 | 40% | -5.9 |
| Todo | 862 | +0.095 | [-0.002, +0.192] | 0.028 | 44% | -28.7 |

### Por año (R neto)

| Año | n | R medio | R total | % R>0 |
|---|---|---|---|---|
| 2010 | 51 | +0.378 | +19.3 | 53% |
| 2011 | 37 | -0.171 | -6.3 | 30% |
| 2012 | 69 | +0.075 | +5.2 | 45% |
| 2013 | 64 | +0.188 | +12.0 | 47% |
| 2014 | 76 | -0.250 | -19.0 | 36% |
| 2015 | 40 | -0.258 | -10.3 | 32% |
| 2016 | 59 | -0.212 | -12.5 | 39% |
| 2017 | 75 | +0.556 | +41.7 | 61% |
| 2018 | 48 | -0.279 | -13.4 | 33% |
| 2019 | 47 | +0.356 | +16.7 | 53% |
| 2020 | 39 | -0.092 | -3.6 | 38% |
| 2021 | 49 | +0.102 | +5.0 | 39% |
| 2022 | 31 | -0.345 | -10.7 | 23% |
| 2023 | 47 | +0.531 | +25.0 | 55% |
| 2024 | 47 | +0.171 | +8.0 | 45% |
| 2025 | 43 | +0.361 | +15.5 | 51% |
| 2026 | 40 | +0.232 | +9.3 | 45% |

### Por grupo — holdout

| Grupo | n | R medio |
|---|---|---|
| Consumer | 83 | +0.346 |
| ETF | 96 | +0.154 |
| Energy | 18 | +0.112 |
| Finance | 93 | +0.030 |
| Health | 85 | +0.048 |
| Industrial | 87 | -0.037 |
| Tech | 261 | -0.053 |

## B. Señal vs entradas aleatorias (mismo símbolo, año, riesgo en ATR y R:R)

Controla el sesgo de supervivencia: el universo se eligió en 2026 sabiendo qué subió. Si la estrategia no supera al null, el resultado viene del universo, no de la señal.

| Periodo | n | Estrategia R bruto | Null R bruto | Diferencia | IC95 diferencia | P(dif≤0) |
|---|---|---|---|---|---|---|
| Holdout | 723 | +0.098 | +0.288 | -0.190 | [-0.296, -0.083] | 1.000 |
| Calibración + vivo | 139 | +0.377 | +0.176 | +0.200 | [-0.057, +0.459] | 0.069 |
| Todo | 862 | +0.143 | +0.270 | -0.127 | [-0.225, -0.031] | 0.996 |

## C. Walk-forward (train 3 años → test 1 año, grid MIN_SCORE × MIN_RR)

Grid: MIN_SCORE [5.4, 5.8, 6.2, 6.6] × MIN_RR [0.8, 1.2]. Se elige la combinación con mayor R neto medio en los 3 años previos (mín. 30 trades cerrados antes del año de test).

| Año test | Elegido (score/RR) | R train | n test | R test | n prod | R prod (5.8/0.8) |
|---|---|---|---|---|---|---|
| 2013 | 5.4/1.2 | +0.151 | 60 | +0.136 | 64 | +0.188 |
| 2014 | 5.4/1.2 | +0.067 | 71 | -0.256 | 76 | -0.250 |
| 2015 | 5.4/0.8 | +0.006 | 40 | -0.258 | 40 | -0.258 |
| 2016 | 6.2/0.8 | -0.093 | 58 | -0.197 | 59 | -0.212 |
| 2017 | 6.2/0.8 | -0.231 | 75 | +0.556 | 75 | +0.556 |
| 2018 | 6.2/0.8 | +0.125 | 48 | -0.279 | 48 | -0.279 |
| 2019 | 6.6/0.8 | +0.099 | 46 | +0.397 | 47 | +0.356 |
| 2020 | 6.6/0.8 | +0.248 | 36 | +0.009 | 39 | -0.092 |
| 2021 | 6.6/0.8 | -0.000 | 49 | +0.115 | 49 | +0.102 |
| 2022 | 6.6/1.2 | +0.230 | 27 | -0.144 | 31 | -0.345 |
| 2023 | 6.6/1.2 | +0.007 | 36 | +0.671 | 47 | +0.531 |
| 2024 | 6.6/1.2 | +0.278 | 40 | +0.309 | 47 | +0.171 |
| 2025 | 6.6/1.2 | +0.330 | 36 | +0.381 | 43 | +0.361 |
| 2026 | 6.2/1.2 | +0.525 | 35 | +0.164 | 40 | +0.232 |

| Serie OOS concatenada | n | R medio | IC95 | P(media≤0) | % R>0 | Max DD (R) |
|---|---|---|---|---|---|---|
| Walk-forward (reoptimizado) | 657 | +0.111 | [-0.003, +0.224] | 0.028 | 44% | -43.0 |
| Prod congelado (mismos años) | 705 | +0.090 | [-0.019, +0.196] | 0.049 | 44% | -25.1 |

### Estabilidad del grid (R neto medio, todo el histórico)

| MIN_SCORE \ MIN_RR | 0.8 | 1.2 |
|---|---|---|
| 5.4 | +0.094 (n=870) | +0.107 (n=789) |
| 5.8 | +0.095 (n=862) | +0.109 (n=783) |
| 6.2 | +0.102 (n=842) | +0.119 (n=765) |
| 6.6 | +0.101 (n=814) | +0.120 (n=738) |

## Limitaciones

- **Survivorship:** universo de 46 símbolos elegido en 2026. Sesgo a favor de la estrategia en el holdout; la prueba B lo controla parcialmente.
- **Earnings:** yfinance devuelve un número limitado de fechas históricas; en los primeros años el filtro de earnings puede no aplicar (sesgo en contra: entran trades que en vivo se bloquearían).
- **Breadth:** XLRE (2015) y XLC (2018) no existen al inicio → breadth con menos ETFs en los primeros años.
- **Ajuste manual** (`market_context_stocks.json`) no es reproducible históricamente y no se aplica.
- Correlation guard aplicado por barra de señal (misma aproximación que backtest.py).