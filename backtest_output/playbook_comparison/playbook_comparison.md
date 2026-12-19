# Comparacion de Playbooks — Fase B

- Capital inicial: **$10,000**
- Riesgo por trade: **1.0%**
- Costos: comision **$1.0** + slippage **0.05%/lado**
- Monte Carlo: **2000** runs (bootstrap)

## Comparacion head-to-head

| playbook   |   n |   win_rate_pct |   expectancy |   expectancy_with_costs |   max_drawdown_pct |   mc_worst_drawdown |   mc_prob_profit_pct |   rolling_sharpe_avg |   edge_degradation |
|:-----------|----:|---------------:|-------------:|------------------------:|-------------------:|--------------------:|---------------------:|---------------------:|-------------------:|
| all        | 131 |          46.56 |        0.284 |                   0.241 |             -14.36 |               -16.6 |                98.35 |                0.189 |              0.574 |
| breakout   | 131 |          46.56 |        0.284 |                   0.241 |             -14.36 |               -16.6 |                98.35 |                0.189 |              0.574 |
| pullback   |   0 |         nan    |      nan     |                 nan     |             nan    |               nan   |               nan    |              nan     |            nan     |
| hybrid     |   0 |         nan    |      nan     |                 nan     |             nan    |               nan   |               nan    |              nan     |            nan     |

## Distribucion de R

| playbook   |   n |   median_r |   std_r |   skew |   min_r |   p05_r |   p95_r |   max_r |
|:-----------|----:|-----------:|--------:|-------:|--------:|--------:|--------:|--------:|
| all        | 131 |     -0.252 |   1.519 |   0.35 |  -4.124 |  -1.119 |   2.754 |   4.272 |
| breakout   | 131 |     -0.252 |   1.519 |   0.35 |  -4.124 |  -1.119 |   2.754 |   4.272 |
| pullback   |   0 |    nan     | nan     | nan    | nan     | nan     | nan     | nan     |
| hybrid     |   0 |    nan     | nan     | nan    | nan     | nan     | nan     | nan     |

## Equity Curve + Monte Carlo

| playbook   |   final_capital |   total_return_pct |   mc_median_capital |   mc_p05_capital |   mc_p95_capital |   mc_median_drawdown |   mc_max_consec_losses_p95 |
|:-----------|----------------:|-------------------:|--------------------:|-----------------:|-----------------:|---------------------:|---------------------------:|
| all        |         14284.1 |              42.84 |             14131.4 |          10743.1 |          18583.5 |                -9.18 |                         11 |
| breakout   |         14284.1 |              42.84 |             14131.4 |          10743.1 |          18583.5 |                -9.18 |                         11 |
| pullback   |           nan   |             nan    |               nan   |            nan   |            nan   |               nan    |                        nan |
| hybrid     |           nan   |             nan    |               nan   |            nan   |            nan   |               nan    |                        nan |

## Veredicto comparativo
