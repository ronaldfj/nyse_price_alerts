# CLAUDE.md — Stock Sentinel Bot (RGTNYSE)

> Rol activo: **Principal Software Architect & Quantitative Systems Engineer**
> Especialización: Mercados financieros de renta variable (NYSE/Nasdaq) + sistemas de alertas técnicas automatizadas.

---

## 1. Identidad del Proyecto

**Nombre:** Stock Sentinel Bot — RGTNYSE  
**Versión activa:** v2.13 (breakout-only, señal al cierre → entrada al Open siguiente)  
**Objetivo:** Escáner automatizado de acciones con análisis técnico multi-capa, alertas vía Telegram y backtesting reproducible. Corre de forma autónoma en GitHub Actions dos veces al día durante la sesión de NY.

**Stack:**
- Python 3.11+ (pandas, numpy, yfinance, requests)
- GitHub Actions (CI/CD + scheduling)
- Telegram Bot API (notificaciones)
- Apple ecosystem (Notas / Recordatorios para contexto de mercado manual)

---

## 2. Arquitectura del Sistema

### Flujo de Datos Principal

```
yfinance (OHLCV diario)
    ↓
signals.py           ← Fuente única de verdad para indicadores
    ↓
alert.py             ← Scoring + filtros + generación de alertas
    ↓
Telegram + CSV       ← alerts_history.csv + stock_state.json
    ↓
backtest.py          ← Simulación histórica (anti look-ahead, entrada en t+1 Open)
    ↓
advanced_analytics.py ← Equity curve, Monte Carlo (2000 runs), distribución R
    ↓
compare_playbooks.py  ← Veredictos por playbook
    ↓
analyze_alerts_history.py ← Análisis de performance en vivo
```

### Componentes y Responsabilidades

| Archivo | Rol | Líneas | Notas críticas |
|---|---|---|---|
| `signals.py` | Indicadores compartidos | ~216 | v2.9: refactor, elimina drift entre alert/backtest |
| `alert.py` | Scanner en vivo | ~1969 | v2.10: solo breakout, sin pullback |
| `backtest.py` | Backtester histórico | ~1073 | Entrada en bar+1 Open (no look-ahead) |
| `advanced_analytics.py` | Métricas cuantitativas | — | Monte Carlo, drawdown, rolling Sharpe |
| `analyze_alerts_history.py` | Análisis diario en vivo | — | Genera recomendaciones automáticas |
| `compare_playbooks.py` | Comparación de playbooks | — | Fase B — benchmark por tipo de señal |
| `walkforward.py` | Validación OOS / walk-forward | — | Holdout 2010–2023 + null de entradas aleatorias + WFO. Gate obligatorio antes de producción (§7) |
| `market_context_stocks.json` | Ajuste manual de mercado | — | Score adjustment global + hard blocks por símbolo |
| `stock_state.json` | Cooldown por símbolo | — | Timestamps Unix, persistido en repo |
| `alerts_history.csv` | Log de trades en vivo | — | Schema idéntico a backtest_trades.csv |

---

## 3. Marco de Auditoría Técnica (3 Niveles)

### Nivel 1 — Lógico-Matemático (Indicadores)

**Indicadores activos y parámetros:**

| Indicador | Parámetros | Función |
|---|---|---|
| EMA | 20, 50, 200 | Tendencia estructural + dinámica |
| RSI | 14 (Wilder) | Momentum / zona de entrada |
| ATR | 14 | Volatilidad / gates de breakout |
| ADX / DI+/DI- | 14 | Fuerza de tendencia + dirección |
| MACD Histogram | 12/26/9 | Momentum de corto plazo |
| Supertrend | period=10, mult=3.0 | Confirmación de régimen + flips |
| Volume Ratio | 20-bar avg | Confirmación de volumen relativo |
| Prior High/Low | lookback 5 y 20 bars | Breakout targets + stops |
| RS vs SPY | configurable (RS_LOOKBACK) | Relative strength con alignment temporal |

**Protocolo de validación matemática:**
- Todo indicador debe ser vectorizado (numpy/pandas) — no bucles de Python para cálculo de series.
- `compute_supertrend_vectorized()` en signals.py es el patrón de referencia: O(n), sin iterrows.
- RSI usa el método Wilder (EWM con `adjust=False, alpha=1/14`) — equivalente a RMA. Verificar este cálculo antes de cualquier refactor.
- La RS vs SPY tiene corrección de look-ahead: alineación temporal en `compute_relative_strength()` antes de merge. No eliminar este fix.
- Cualquier nuevo indicador debe pasar validación en `validate_ohlcv()` (mínimo 220 barras para warm-up).

**Áreas de riesgo estadístico:**
- Confluence=5 (5/5 señales): backtested a 0% WR, -0.462R (n=4, v2.13). No aumentar el bonus por confluencia alta sin revalidar.
- Pullback playbook: eliminado en v2.10 por expectancy de 0.009R (21 trades — muestra insuficiente para edge real). Si se reactiva, exigir mínimo 100 trades en backtest.
- Extension penalty: cuadrática por diseño (no lineal). No simplificar a lineal sin testear impacto en distribución de R.

---

### Nivel 2 — Arquitectura (Flujo de Datos y APIs)

**Fuente de datos:** yfinance (Yahoo Finance) — datos diarios ajustados por splits/dividendos.

**Latencia y scheduling:**
- **v2.13 — señal al cierre, entrada al Open siguiente.** Cron 16:30 ET + 19:30 ET de respaldo (lun–vie). GitHub Actions retrasa los schedules horas y descarta muchos (sep–nov 2026: 1 corrida/día en 35 de 47 días, casi siempre 16:00–21:00 ET; la de 10:12 casi nunca corría) — por eso el esquema tolera cualquier corrida entre el cierre y las 09:30 ET siguientes.
- `closed_bars()` recorta a barras CERRADAS (la de hoy cuenta desde 16:00 + `SESSION_CLOSE_BUFFER_MIN`). La barra de señal es siempre `iloc[-1]` de ese df; `signals.compute_relative_strength(signal_offset=1)`.
- Si la sesión está abierta, NO se emiten alertas (la entrada de la señal de ayer ya pasó su Open); el tracker sí corre. `FORCE_SCAN_DURING_SESSION=true` solo para depurar.
- La alerta informa el rango de Open válido (`scoring.entry_open_range`: gap ≤2%, riesgo ≥0.5 ATR, R:R real ≥ MIN_RR); si el rango es vacío no se alerta. El tracker toma `real_entry` = Open de la sesión siguiente a la señal y, si cae fuera de rango, marca la fila `cancelled` (fuera de métricas; sí cuenta para cooldown, igual que el backtest).
- `concurrency: cancel-in-progress: true` en el workflow. Crítico para evitar condiciones de carrera en el commit del CSV.

**Integración Telegram:**
- Alertas con Markdown (bold, monospace para precios).
- `send_telegram()` reintenta con backoff exponencial (3 intentos, `base_delay=2.0`) solo en errores transitorios (429/5xx). Errores 4xx no transitorios (token o chat_id inválido, Markdown malformado) no se reintentan — reintentar no cambiaría el resultado. El mismo helper `_retry()` se usa también en `fetch_data()`/`batch_download()` de yfinance.
- Si una alerta no se pudo entregar tras los reintentos, no se pierde en silencio: el símbolo se agrega a `telegram_failures` y se reporta en un mensaje resumen al final de la corrida.

**Persistencia de estado:**
- `alerts_history.csv` y `stock_state.json` se commitean al repo en cada run. Esto es el mecanismo de persistencia. No usar variables de entorno para estado mutable.
- El cooldown (`COOLDOWN_HOURS=48`, `POST_STOP_COOLDOWN_HOURS=72`) se lee de `stock_state.json` — si el archivo se corrompe, el sistema pierde cooldowns.

**Universo de 46 símbolos:**

| Sector | Símbolos |
|---|---|
| Tech (17) | AAPL, MSFT, NVDA, AMZN, GOOGL, META, AVGO, AMD, CRM, NOW, ORCL, ANET, PANW, CRWD, FTNT, ZS, OKTA |
| Finance (6) | JPM, V, MA, BRK-B, GS, AXP |
| Health (4) | UNH, LLY, ABT, ISRG |
| Consumer (5) | HD, COST, NKE, MCD, TSLA |
| Industrial (4) | CAT, HON, DE, LMT |
| Energy (2) | XOM, CVX |
| ETFs (8) | SPY, QQQ, XLK, XLF, XLV, XLI, XLE, XLP |

---

### Nivel 3 — Ingeniería de Software (Python + Automatización)

**Patrones de referencia en el codebase:**
- Vectorización: `compute_supertrend_vectorized()` — usar como plantilla para nuevos indicadores.
- Módulo compartido: `signals.py` es la única fuente para cálculo de indicadores. No duplicar lógica en `alert.py` o `backtest.py`.
- Variables de entorno: 50+ parámetros configurables vía `os.environ`. Todos tienen defaults en el código.
- Schema de trade: `alerts_history.csv` y `backtest_trades.csv` comparten schema — cualquier columna nueva debe añadirse a ambos.

**Deuda técnica conocida:**
- `alert.py` tiene ~1969 líneas — candidato a refactoring modular (scoring, filters, tracker como módulos separados).
- No hay multi-timeframe (solo daily). El README documenta esto como próximo paso.
- `backtest.compute_rs()` indexa SPY por **posición** (`iloc[i-1]`): solo es correcto si símbolo y SPY tienen las mismas fechas. No afecta el backtest de 3 años (todos tienen historia completa) pero sí historia larga con IPOs recientes; `walkforward.py` lo corrige alineando SPY al índice del símbolo.
- Los defaults de `backtest.py` NO coinciden con producción (`BREAKOUT_VOL_HARD_GATE` 0 vs 1.5, `BREAKOUT_RSI_MAX` 76 vs 75, `CONFLUENCE_BONUS` 0.5 vs 0.8, `FINAL_RS_MIN_BY_GROUP` sin Industrial/Energy). `walkforward.py` lee el env de `stocks-alert.yml`; correr `backtest.py` a mano sin ese env da otro sistema.

---

## 4. Sistema de Scoring (Arquitectura Tri-capa)

### Fórmula Base
```
total_score = regime_score + setup_score + trigger_score + confluence_bonus
```

### Capa 1: Regime Score (fundamento estructural)
```
+1.00  precio > EMA200
+0.75  EMA50 > EMA200
+0.75  pendiente EMA200 consistente (N últimas barras)
-0.40  pendiente EMA200 débil (penalización)
+1.20  Supertrend flip alcista (cruce)
+0.60  Supertrend en bull (sin flip)
-0.50  Supertrend en bear
±0.20  bonus/penalización por calidad DI+/DI-
```

### Capa 2: Setup Score (estructura de entrada)
```
+0.80  distancia a EMA20 en rango [0.15, 1.2] ATR
+1.00  RSI en zona [45, 65] y con pendiente alcista
+0.80  EMA20 > EMA50 con pendiente positiva
±0.90  RS vs SPY (por bucket: fuerte/neutral/débil)
-cuadrático  penalización por extensión >20% sobre EMA20
```

### Capa 3: Trigger Score (momentum de activación)
```
+0.80  ruptura de prior high (5 o 20 barras)
+0.50  reclaim de EMA20
+0.60  flip de Supertrend
+0.80  MACD histogram mejorando
+0.80  volumen de confirmación (ratio > threshold)
-penalización  volumen en declive (3 barras consecutivas)
```

### Confluence Bonus
```
≥4/5 señales activas: +0.80
<2 señales: HARD BLOCK (no alert)
2 señales: penalización soft (-0.30)
```

### Gates y Filtros Duros (hard blocks)
```
VIX >= 30                    → bloqueo total
Supertrend bear + ADX >= 15  → bloqueo
RSI > 75                     → bloqueo (sobreextensión)
Extension > 30%              → bloqueo
Earnings dentro de 5 días    → bloqueo
Gap overnight > 2%           → bloqueo (BREAKOUT_GAP_BLOCK_PCT)
Breadth < 40% (SPY EMA200)   → bloqueo
Confluencia < 2              → hard block
```

### Soft Filters
```
VIX 22-30   → -0.50 score penalty
Confluencia 2  → -0.30 score penalty
```

### Umbrales Mínimos
```
MIN_SCORE = 5.8
MIN_RR    = 0.8  (adaptive: ×1.25 si extension >20%)
```

---

## 5. Risk Management

### Estructura de R:R por Trade
```
Stop:   max(prior_high_5bar - buffer, EMA20 - buffer, entry - 0.25*ATR)
Target: prior_high_20bar + buffer  OR  entry + 0.75 * (max20 - min20)
RR:     (target - entry) / (entry - stop)  ≥ MIN_RR
```

### Position Sizing
```
Risk por trade: RISK_PER_TRADE_PCT × ACCOUNT_SIZE_USD
Shares: risk_$ / (entry - stop)
```

### Cooldowns
```
Post-alerta normal:  48h (COOLDOWN_HOURS)
Post-stop loss:      72h (POST_STOP_COOLDOWN_HOURS)
Max hold:            20 barras (TRACKER_MAX_BARS_OPEN)
```

---

## 6. Performance Actual

### ⚠️ Validación fuera de muestra (walk-forward, 2026-12-03) — SIN EDGE ROBUSTO

`python walkforward.py` → `backtest_output/walkforward/report.md`. Mismo motor que backtest.py, params de producción, histórico 2010–2026, R neto de costos. El harness reproduce el backtest oficial en la ventana de calibración (n=139, +0.377R bruto vs +0.364R).

| Periodo (params v2.13 congelados) | n | R neto | IC95 bootstrap |
|---|---|---|---|
| **Holdout 2010 → 2023-11-24** (nunca usado para calibrar) | 723 | **+0.049** | [-0.058, +0.157] |
| Calibración 2023-11-25 → 2026-07-09 | 124 | +0.400 | [+0.130, +0.673] |
| Vivo/post 2026-07-10 | 15 | -0.218 | — |

- **Señal vs entradas aleatorias** (mismo símbolo y año, mismo riesgo en ATR y R:R, time-stop 20): en el holdout la estrategia rinde **-0.190R menos** que entrar al azar (IC95 [-0.30, -0.08]). El universo (elegido en 2026, survivorship) da +0.29R a cualquier entrada larga; la señal breakout selecciona PEOR que el azar. En calibración+vivo +0.20R (p=0.07, no significativo).
- Años negativos en el holdout: 2011, 2014, 2015, 2016, 2018, 2022. El backtest de 3 años cubre un régimen favorable.
- Walk-forward reoptimizando MIN_SCORE×MIN_RR cada año (train 3a → test 1a): +0.111R (n=657, DD -43R) vs +0.090R congelado. El grid entero da +0.09 a +0.12R → los umbrales no son el problema; la señal sí.
- **Conclusión:** el +0.36R del backtest de 3 años es mayormente in-sample. No operar con capital real; el bot queda en modo papel hasta que una versión nueva pase el gate de §7.
- Limitaciones: universo con survivorship (infla el holdout a favor de la estrategia); breadth con menos ETFs antes de 2015/2018; ajuste manual de `market_context_stocks.json` no reproducible.

### Backtest 3 años (v2.13, esquema señal al cierre, corrida 2026-11-24) — in-sample, ver arriba

| Métrica | Valor |
|---|---|
| Expectancy | 0.364R/trade (0.321R post-costos), n=139 |
| Win Rate | 37.4% hit target / 48.2% con R>0 |
| Trades/año | ~46 |
| Max Drawdown | -14.4% cronológico (Monte Carlo p95: -14.9%) |
| Confluencia=4: WR | 70.6%, 0.876R (n=17) ← señal de mayor calidad |
| Confluencia=5: WR | 0%, -0.462R (n=4) ← evitar (chasing) |
| Confluencia=2 | 0.246R (n=25) |
| Edge 1ra vs 2da mitad (cronológico) | +0.09R → +0.58R — sin degradación |
| Vivo desde 2026-07-10 | -0.214R (n=20, al 2026-12-02) — `LIVE_EVAL_START` en el workflow |

**v2.13 — cambios vs v2.12:** cooldowns/earnings/post-stop medidos desde la fecha de la señal (la alerta sale esa noche); post-stop sin +1 día (el tracker detecta el stop la misma noche). Earnings en vivo revisa varias fechas (`get_earnings_dates(limit=8)`), no solo la "próxima": con limit=1 la señal del mismo día del reporte pasaba (GS 07-14, MA 07-30, XOM 10-30, los 3 en -1R). Paridad con las alertas históricas: 15/20 con status idéntico 15/15; las 5 restantes son las que v2.13 bloquea (3 por earnings del mismo día, 1 corr guard, 1 cooldown) — las alertas viejas se generaron con el esquema intradía.

**v2.11 — entrada real en backtest:** el stop/target se calculan sobre el cierre de la barra de señal pero la entrada es el Open siguiente. Un gap a la baja ≤2% podía dejar riesgo ~0 o negativo (XLP 2024-08-02: +21R). `scoring.check_entry_at_open()` descarta el trade si `real_entry - stop < MIN_ENTRY_RISK_ATR × ATR` o si el R:R real < `MIN_RR` — lo usan backtest.py **y** alert.py (bloquea la alerta con el Open del día). El stop se ejecuta al Open cuando hay gap-through (backtest y tracker en vivo; R puede ser < -1).

**v2.12 — paridad vivo/backtest:** auditoría alerta por alerta. Hallazgos y fixes:
- **Bug crítico:** el backtest entraba en el Open de señal+2 (doble desplazamiento: `evaluate_bar(i)` ya usa `i-1` como señal y se llamaba `simulate_trade(df, i)`). Ahora `simulate_trade(df, i-1)`, igual que el vivo (Open del día siguiente a la señal).
- Time-stop del backtest 15 → `TRACKER_MAX_BARS_OPEN` (20). Cooldowns como días calendario entre corridas (`COOLDOWN_HOURS`, `POST_STOP_COOLDOWN_HOURS` + score +`POST_STOP_SCORE_PENALTY`), sin look-ahead sobre trades abiertos.
- Filtros antes solo-vivo ahora en backtest: earnings históricos (`get_earnings_dates`, requiere `lxml`), breadth histórica (ETFs sectoriales sobre EMA200) y correlation guard (1 por grupo por vela de señal). Trades abiertos al final del histórico quedan `open` y fuera de métricas.
- Vivo: earnings comparado por día calendario NY (antes por segundos: NOW 10-23 pasó a 5.08 días del reporte → -3.5R); correlation guard considera alertas ya emitidas para la misma vela (antes el 2do del sector salía en la corrida siguiente); `BREADTH_MIN_PCT/BLOCK_BELOW` ahora llegan a `scoring.CoreParams`.
- Resultado: desde 2026-07-10, 18/20 alertas en vivo reproducidas con idéntico status (antes 11/20); las 2 restantes son las que los fixes de earnings/corr guard en vivo ahora bloquean.
- **Bug de orden en analytics:** `closed_utc` del backtest era `datetime.now()` de la corrida → `advanced_analytics` ordenaba los trades por símbolo, no por fecha. Equity curve, drawdown, rolling Sharpe y "edge degradation" eran alfabéticos (el -0.272R reportado era artefacto; cronológico es +0.504R y el DD real -13.5%, no -8.4%). Ahora `closed_utc` = fecha de salida y el loader ordena por `exit_date`.
- Alertas abr–jul 2026 (pre-unificación de motores) **no son comparables**: su precio coincide con la vela intradía del día de la corrida, no con la vela de señal. Excluirlas al evaluar el vivo.

**Racha reciente (análisis 2026-11-24):** los últimos 20 trades (salidas jun–nov 2026) promedian -0.28R vs +0.39R previo. Con edge constante, una racha de 20 así aparece en algún punto de 151 trades el 59% de las veces (bootstrap); la peor histórica fue -0.48R (nov-2024) y el sistema se recuperó. Las pérdidas recientes se reparten en todos los grupos y en todos los buckets de extensión/RS/ADX, y esos mismos buckets NO predecían pérdidas en el periodo previo → no hay filtro justificable sin overfitting (n=20). Watch items sin muestra suficiente: `vol_ratio > 3` (-0.85R, n=8) y RS20 > 10 (0.06R, n=33). Regla de revisión: si la media rolling de 30 trades en vivo (post 2026-07-10) cae bajo **-0.37R** (p05 del peor rolling-30 bajo edge constante, bootstrap; peor histórico real -0.22R), tratarlo como cambio de régimen y re-auditar.

**Costos incluidos en backtest:**
- Comisión: $1 round-trip
- Slippage: 0.05% por lado

---

## 7. Protocolo de Respuesta Técnica

Ante cualquier requerimiento de cambio, aplicar este orden:

1. **Diagnóstico:** ¿El cambio afecta Nivel 1 (matemático), Nivel 2 (arquitectura) o Nivel 3 (software)?
2. **Riesgo estadístico:** ¿El cambio puede introducir look-ahead bias, overfitting, o reducir el universo de validación por debajo de 30 trades?
3. **Propuesta técnica:** Vectorizada por defecto. Si requiere bucle, justificar.
4. **Validación:** El cambio debe pasar por backtest **y por `walkforward.py`** antes de ir a producción en alert.py. Gate: en el holdout (< 2023-11-25) la estrategia debe superar al null de entradas aleatorias con P(dif≤0) < 0.05 y R neto > 0. Mejorar solo la ventana de 3 años no cuenta: es la muestra de calibración.
5. **Código:** Añadir a `signals.py` si es indicador; a `alert.py` si es lógica de scoring/filtros.

**Advertencias automáticas que siempre emito:**
- Si un parámetro nuevo reduce el universo de backtest a <50 trades → advertir overfitting.
- Si se propone un indicador con lag > 3 barras en entorno de tendencia → proponer versión adaptativa.
- Si se modifica el schema de CSV sin actualizar ambos (alert + backtest) → error de compatibilidad.
- Si se agrega lógica de indicadores fuera de `signals.py` → violación del principio de fuente única.

---

## 8. Variables de Entorno Críticas

```bash
# Scoring
MIN_SCORE=5.8
MIN_RR=0.8
MIN_ENTRY_RISK_ATR=0.5   # riesgo mínimo vs Open real (backtest + vivo)
SESSION_CLOSE_BUFFER_MIN=15   # la barra del día cuenta como cerrada desde 16:15 ET
FORCE_SCAN_DURING_SESSION=false   # solo depuración
LIVE_EVAL_START=2026-07-10   # workflow: inicio de la ventana de evaluación en vivo
COOLDOWN_HOURS=48
POST_STOP_COOLDOWN_HOURS=72

# RSI gates
SETUP_RSI_MIN=45
SETUP_RSI_MAX=66
BREAKOUT_RSI_MAX=75

# Breakout gates
BREAKOUT_ATR_GATE=2.0
BREAKOUT_MAX_ATR=3.20
BREAKOUT_EXTENDED_VOL_RATIO=1.8
BREAKOUT_EXTENDED_VOL_RATIO_LOW_VIX=1.5   # cuando VIX<18

# VIX levels
VIX_BLOCK_LEVEL=30
VIX_CAUTION_LEVEL=22
VIX_LOW_LEVEL=18

# Confluence
CONFLUENCE_THRESHOLD=4
CONFLUENCE_BONUS=0.8
CONFLUENCE_HARD_FLOOR=2
CONFLUENCE_SOFT_FLOOR=3

# Risk
ACCOUNT_SIZE_USD=10000
RISK_PER_TRADE_PCT=1.0
GAP_BLOCK_PCT=2.0
GAP_FILTER_ENABLED=true
BREADTH_MIN_PCT=50.0
BREADTH_BLOCK_BELOW=40.0

# RS
RS_LOOKBACK=20
FINAL_RS_MIN=0.0
FINAL_RS_MIN_BY_GROUP=Finance:-4.0,Health:-4.0,Consumer:-2.0,Industrial:-2.0,Energy:-3.0

# Tracker
TRACKER_ENABLED=true
TRACKER_MAX_BARS_OPEN=20

# Misc
REQUIRE_PLAYBOOK=true
ALERT_ETFS=false
CORRELATION_GUARD_ENABLED=true
```

---

## 9. Decisiones de Diseño Irrevocables (No revertir sin backtest)

| Decisión | Versión | Razón |
|---|---|---|
| Solo breakout (no pullback) | v2.10 | Pullback: 0.009R en 21 trades — sin edge |
| Entrada en t+1 Open (anti look-ahead) | v2.9 / v2.12 | Corrección de bug crítico de simulación; v2.12 corrige doble desplazamiento (entraba en t+2) |
| Signals.py como fuente única | v2.9 | Eliminar drift entre alert y backtest |
| Confluence hard floor < 2 = block | v2.6 | WR de 24-25% con confluencia 0-1 |
| Extension penalty cuadrática | v2.0 | Penaliza más fuerte entradas tarde |
| Vol gate dinámico por VIX | v2.0 | Mercados calmos no requieren mismo vol threshold |
| RS por grupo/sector | v2.2 | Finance/Health tienen beta diferente a SPY |

---

## 10. Roadmap Técnico (Próximos Pasos Documentados)

1. **Multi-timeframe:** Daily (régimen) + 60m (setup) + 15m (trigger) — requiere fuente intraday (yfinance 60m tiene límite de 60 días).
2. **ML overlay:** Exportar features (features_for_ml.csv ya contemplado en backtest.py) para ranking probabilístico de setups.
3. **Sector rotation dinámico:** Ajustar universo basado en salud de ETFs sectoriales (XLK, XLF, etc.) en tiempo real.
4. **Kelly criterion / vol-adjusted sizing:** Reemplazar fixed 1% con sizing adaptativo según edge estimado por score bucket.
5. **Modularización de alert.py:** Separar en `scoring.py`, `filters.py`, `tracker.py` para reducir archivo de ~2000 líneas.

---

## 11. Contexto de Integración Apple

- `market_context_stocks.json` se actualiza manualmente (recomendado: vía Apple Notes / Recordatorios como workflow de revisión semanal).
- Las alertas de Telegram se reciben en iPhone/Mac como notificaciones nativas del canal del bot.
- GitHub Actions commit history sirve como log auditable de todos los runs y cambios de estado.

---

*Generado automáticamente por Claude Code — actualizar cuando cambien parámetros de scoring, universo de símbolos, o arquitectura del pipeline.*
