"""
walkforward.py — Validación fuera de muestra del motor v2.13 (Stock Sentinel)
=============================================================================

Responde una sola pregunta: ¿hay edge real, o el +0.36R del backtest de 3 años es
producto de calibrar sobre la misma muestra?

Usa el MISMO motor que backtest.py (backtest_symbol → scoring.evaluate_core +
simulate_trade, entrada al Open siguiente, cooldowns, earnings, breadth, corr guard)
con los parámetros de PRODUCCIÓN leídos de .github/workflows/stocks-alert.yml.

Tres pruebas:
  A. Holdout congelado — params v2.13 sin tocar sobre todo el histórico disponible.
     El periodo anterior a CALIBRATION_START nunca se usó para decidir parámetros.
  B. Null de entradas aleatorias — por cada trade de la estrategia, K entradas al azar
     en el mismo símbolo y año, con el mismo riesgo en ATR y el mismo R:R, mismo
     time-stop. Mide si la SEÑAL agrega algo sobre "estar comprado en este universo"
     (el universo se eligió en 2026 con hindsight: NVDA, LLY, AVGO... → survivorship).
  C. Walk-forward anclado en el tiempo — cada año de test se elige la mejor combinación
     de un grid chico (MIN_SCORE × MIN_RR) usando SOLO los 3 años previos. Se concatena
     el resultado de los años de test.

Uso:
  python walkforward.py                 # corrida completa (descarga y cachea datos)
  python walkforward.py --start 2010-01-01 --k-null 20 --jobs 8

Salidas: backtest_output/walkforward/  (report.md + CSVs)
"""
from __future__ import annotations

import argparse
import os
import pickle
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
WORKFLOW = ROOT / ".github" / "workflows" / "stocks-alert.yml"
CALIBRATION_START = "2023-11-25"   # ventana del backtest de 3 años usado para calibrar v2.10–v2.13
LIVE_EVAL_START = "2026-07-10"
COMMISSION_RT = 1.0                # $ round-trip (igual que advanced_analytics)
SLIPPAGE_PCT = 0.05                # % por lado
RISK_BUDGET = 100.0                # 1% de 10k
GRID_MIN_SCORE = [5.4, 5.8, 6.2, 6.6]
GRID_MIN_RR = [0.8, 1.2]
TRAIN_YEARS = 3
MIN_TRAIN_TRADES = 30


# ---------------------------------------------------------------------------
# Entorno de producción (antes de importar backtest: lee os.environ al importar)
# ---------------------------------------------------------------------------

def load_production_env() -> dict[str, str]:
    """Extrae KEY: "valor" del step 'Ejecutar scanner' del workflow (sin secrets)."""
    env: dict[str, str] = {}
    text = WORKFLOW.read_text(encoding="utf-8")
    for m in re.finditer(r'^\s+([A-Z][A-Z0-9_]+):\s*"?([^"#\n]*?)"?\s*(?:#.*)?$', text, re.M):
        key, val = m.group(1), m.group(2).strip()
        if "${{" in val or key.endswith("_FILE"):
            continue
        env[key] = val
    return env


PROD_ENV = load_production_env()
os.environ.update(PROD_ENV)

import logging  # noqa: E402

import yfinance as yf  # noqa: E402

import backtest as bt  # noqa: E402

logging.getLogger("backtest").setLevel(logging.WARNING)
log = logging.getLogger("walkforward")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")


# ---------------------------------------------------------------------------
# Datos (cacheados en disco: yfinance es lento y limita requests)
# ---------------------------------------------------------------------------

def _history(sym: str, start: str) -> pd.DataFrame | None:
    for attempt in range(3):
        try:
            df = yf.Ticker(sym).history(start=start, interval="1d", auto_adjust=True)
            if df is not None and not df.empty:
                return df.dropna(subset=["Open", "High", "Low", "Close", "Volume"])
        except Exception as exc:  # noqa: BLE001
            log.warning("%s intento %s: %s", sym, attempt + 1, exc)
            time.sleep(2 ** attempt)
    return None


def _earnings(sym: str) -> list:
    if sym in bt.INDEX_ETFS or sym in bt.SECTOR_ETFS:
        return []
    try:
        ed = yf.Ticker(sym).get_earnings_dates(limit=100)
        if ed is None or ed.empty:
            return []
        return sorted({pd.Timestamp(t).date() for t in ed.index})
    except Exception as exc:  # noqa: BLE001
        log.warning("%s: earnings no disponibles (%s)", sym, exc)
        return []


def load_data(start: str, cache_dir: Path, refresh: bool) -> dict:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"data_{start}.pkl"
    if path.exists() and not refresh:
        log.info("Datos desde cache: %s", path)
        return pickle.loads(path.read_bytes())

    # warm-up: 220 barras antes del primer día evaluado
    fetch_start = (pd.Timestamp(start) - pd.DateOffset(days=400)).date().isoformat()
    data: dict = {"symbols": {}, "earnings": {}}
    log.info("Descargando SPY / VIX / breadth desde %s...", fetch_start)
    data["spy"] = _history("SPY", fetch_start)
    data["vix"] = _history("^VIX", fetch_start)

    above_cols = []
    for sym in bt.BREADTH_PROXY_SYMBOLS:
        df = _history(sym, fetch_start)
        if df is None or len(df) < 200:
            continue
        ema200 = df["Close"].ewm(span=200, adjust=False).mean()
        idx = [pd.Timestamp(t).date().isoformat() for t in df.index]
        # mismas 200 barras de warm-up que alert.py: antes de eso el ETF no cuenta
        above = pd.Series((df["Close"] > ema200).values, index=idx, dtype=float)
        above.iloc[:200] = np.nan
        above_cols.append(above)
    pct = pd.concat(above_cols, axis=1).mean(axis=1, skipna=True) * 100.0
    data["breadth"] = {d: round(float(v), 1) for d, v in pct.dropna().items()}

    for sym in bt.STOCK_NAMES:
        df = _history(sym, fetch_start)
        if df is None or len(df) < 260:
            log.warning("%s: sin datos suficientes", sym)
            continue
        data["symbols"][sym] = df
        data["earnings"][sym] = _earnings(sym) if bt.EARNINGS_FILTER_ENABLED else []
        log.info("  %s: %s barras desde %s | %s fechas de earnings", sym, len(df),
                 df.index[0].date(), len(data["earnings"][sym]))
        time.sleep(0.3)

    path.write_bytes(pickle.dumps(data))
    return data


# ---------------------------------------------------------------------------
# Motor (worker): mismo backtest_symbol, con params del combo
# ---------------------------------------------------------------------------

_DATA: dict = {}


def _init_worker(data_path: str) -> None:
    global _DATA
    _DATA = pickle.loads(Path(data_path).read_bytes())


def _set_params(min_score: float, min_rr: float) -> None:
    bt.MIN_SCORE = min_score
    bt.MIN_RR = min_rr
    bt._CORE_PARAMS = replace(bt._CORE_PARAMS, min_rr=min_rr)


def _run_symbol(args: tuple) -> list[dict]:
    sym, min_score, min_rr, start = args
    _set_params(min_score, min_rr)
    df = _DATA["symbols"][sym]
    # FIX vs backtest.py: compute_rs() indexa SPY por POSICIÓN (iloc[i-1]); solo es
    # correcto si el símbolo y SPY tienen exactamente las mismas fechas. Con histórico
    # largo (CRWD 2019, ZS 2018, ...) no las tienen → alineamos SPY al índice del símbolo.
    spy_closes = _DATA["spy"]["Close"].reindex(df.index).ffill()
    trades = bt.backtest_symbol(
        sym, df, spy_closes, _DATA["vix"], pd.Timestamp(start, tz="UTC"),
        breadth_map=_DATA["breadth"], earnings_dates=_DATA["earnings"].get(sym, []),
    )
    for t in trades:
        t["min_score"], t["min_rr"] = min_score, min_rr
    return trades


def run_combo(pool: ProcessPoolExecutor, symbols: list[str], min_score: float, min_rr: float, start: str) -> pd.DataFrame:
    rows: list[dict] = []
    for res in pool.map(_run_symbol, [(s, min_score, min_rr, start) for s in symbols]):
        rows.extend(res)
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    if bt.CORRELATION_GUARD_ENABLED:
        df = bt.apply_correlation_guard(df).reset_index(drop=True)
    return add_r(df)


# ---------------------------------------------------------------------------
# Métricas
# ---------------------------------------------------------------------------

def add_r(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in ("price", "stop", "exit_price", "target", "atr"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["sig_date"] = df["trigger_candle_utc"].astype(str).str[:10]
    df["sig_year"] = df["sig_date"].str[:4].astype(int)
    risk = df["price"] - df["stop"]
    df["R"] = (df["exit_price"] - df["price"]) / risk
    shares = (RISK_BUDGET / risk).round().clip(lower=1)
    cost = COMMISSION_RT + df["price"] * shares * SLIPPAGE_PCT / 100 * 2
    df["R_net"] = df["R"] - cost / (risk * shares)
    return df[df["status"] != "open"].reset_index(drop=True)


def summarize(r: pd.Series) -> dict:
    r = r.dropna()
    n = len(r)
    if n == 0:
        return {"n": 0}
    rng = np.random.default_rng(7)
    boots = rng.choice(r.values, (5000, n)).mean(axis=1)
    eq = r.cumsum()
    return {
        "n": n,
        "mean_R": r.mean(),
        "ci95_lo": np.percentile(boots, 2.5),
        "ci95_hi": np.percentile(boots, 97.5),
        "p_mean_le_0": float((boots <= 0).mean()),
        "sum_R": r.sum(),
        "wr_pos": (r > 0).mean(),
        "max_dd_R": float((eq - eq.cummax()).min()),
    }


def by_year(df: pd.DataFrame, col: str = "R_net") -> pd.DataFrame:
    rows = []
    for y, g in df.groupby("sig_year"):
        s = summarize(g[col])
        rows.append({"year": y, "n": s["n"], "mean_R": s["mean_R"], "sum_R": s["sum_R"], "wr_pos": s["wr_pos"]})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# B. Null de entradas aleatorias (mismo símbolo/año, misma geometría)
# ---------------------------------------------------------------------------

def _null_symbol(args: tuple) -> list[dict]:
    sym, trades, k, seed = args
    df = bt.add_indicators(_DATA["symbols"][sym])
    years = np.array([pd.Timestamp(t).year for t in df.index])
    atr = df["atr"].to_numpy()
    close = df["Close"].to_numpy()
    opens = df["Open"].to_numpy()
    idx = np.arange(len(df))
    rng = np.random.default_rng(seed)
    out = []
    for t in trades:
        risk = t["price"] - t["stop"]
        if not (t["atr"] > 0 and risk > 0):
            continue
        risk_atr = risk / t["atr"]
        rr_real = (t["target"] - t["price"]) / risk
        cand = idx[(years == t["sig_year"]) & (idx >= 220) & (idx < len(df) - 1)]
        if len(cand) == 0:
            continue
        rs = []
        for b in rng.choice(cand, size=min(k, len(cand)), replace=False):
            a = atr[b]
            if not np.isfinite(a) or a <= 0:
                continue
            entry = float(opens[b + 1])
            stop = entry - risk_atr * a
            target = entry + rr_real * (entry - stop)
            o = bt.simulate_trade(df, int(b), float(close[b]), target, stop)
            if o["status"] in ("open", "no_entry"):
                continue
            rs.append((o["exit_price"] - o["real_entry"]) / (o["real_entry"] - stop))
        if rs:
            out.append({"tid": t["tid"], "null_R": float(np.mean(rs))})
    return out


def run_null(pool: ProcessPoolExecutor, trades: pd.DataFrame, k: int) -> pd.DataFrame:
    trades = trades.assign(tid=np.arange(len(trades)))
    jobs = []
    for i, (sym, g) in enumerate(trades.groupby("symbol")):
        recs = g[["tid", "price", "stop", "target", "atr", "sig_year"]].to_dict("records")
        jobs.append((sym, recs, k, 1000 + i))
    rows: list[dict] = []
    for res in pool.map(_null_symbol, jobs):
        rows.extend(res)
    null = pd.DataFrame(rows)
    if null.empty:
        return null
    return trades.merge(null, on="tid", how="inner")[["tid", "symbol", "sig_date", "sig_year", "R", "null_R"]]


# ---------------------------------------------------------------------------
# C. Walk-forward
# ---------------------------------------------------------------------------

def walk_forward(combos: dict[tuple, pd.DataFrame], first_test_year: int, last_year: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    picks, oos = [], []
    for ty in range(first_test_year, last_year + 1):
        train_lo = ty - TRAIN_YEARS
        best, best_score = None, -np.inf
        for key, df in combos.items():
            # train: trades cuya SALIDA ocurrió antes del año de test (sin usar info futura)
            tr = df[(df["sig_year"] >= train_lo) & (df["sig_year"] < ty) & (df["exit_date"].astype(str) < f"{ty}-01-01")]
            if len(tr) < MIN_TRAIN_TRADES:
                continue
            sc = tr["R_net"].mean()
            if sc > best_score:
                best, best_score = key, sc
        if best is None:
            best, best_score = (5.8, 0.8), np.nan
        te = combos[best]
        te = te[te["sig_year"] == ty]
        prod = combos[(5.8, 0.8)]
        prod_te = prod[prod["sig_year"] == ty]
        picks.append({
            "test_year": ty, "min_score": best[0], "min_rr": best[1],
            "train_mean_R": best_score, "test_n": len(te), "test_mean_R": te["R_net"].mean(),
            "prod_test_n": len(prod_te), "prod_test_mean_R": prod_te["R_net"].mean(),
        })
        oos.append(te)
    return pd.DataFrame(picks), (pd.concat(oos) if oos else pd.DataFrame())


# ---------------------------------------------------------------------------
# Reporte
# ---------------------------------------------------------------------------

def _fmt_sum(name: str, s: dict) -> str:
    if not s.get("n"):
        return f"| {name} | 0 | — | — | — | — | — |"
    return (f"| {name} | {s['n']} | {s['mean_R']:+.3f} | [{s['ci95_lo']:+.3f}, {s['ci95_hi']:+.3f}] | "
            f"{s['p_mean_le_0']:.3f} | {s['wr_pos']*100:.0f}% | {s['max_dd_R']:.1f} |")


def build_report(prod: pd.DataFrame, null: pd.DataFrame, picks: pd.DataFrame, oos: pd.DataFrame,
                 start: str, combos: dict) -> str:
    L = []
    L.append("# Walk-forward / Out-of-sample — Stock Sentinel v2.13\n")
    L.append(f"Generado: {pd.Timestamp.now():%Y-%m-%d %H:%M} · histórico evaluado desde {start} · "
             f"params de producción (`stocks-alert.yml`) · R neto de costos (${COMMISSION_RT:.0f} RT + {SLIPPAGE_PCT}%/lado)\n")

    hold = prod[prod["sig_date"] < CALIBRATION_START]
    calib = prod[(prod["sig_date"] >= CALIBRATION_START)]
    calib_pre_live = calib[calib["sig_date"] < LIVE_EVAL_START]
    post = prod[prod["sig_date"] >= LIVE_EVAL_START]

    L.append("## A. Params congelados v2.13\n")
    L.append("| Periodo | n | R medio | IC95 bootstrap | P(media≤0) | % R>0 | Max DD (R) |")
    L.append("|---|---|---|---|---|---|---|")
    L.append(_fmt_sum(f"**Holdout** (< {CALIBRATION_START}, nunca usado para calibrar)", summarize(hold["R_net"])))
    L.append(_fmt_sum(f"Calibración ({CALIBRATION_START} → {LIVE_EVAL_START})", summarize(calib_pre_live["R_net"])))
    L.append(_fmt_sum(f"Post {LIVE_EVAL_START} (periodo en vivo)", summarize(post["R_net"])))
    L.append(_fmt_sum("Todo", summarize(prod["R_net"])))
    L.append("")
    L.append("### Por año (R neto)\n")
    L.append("| Año | n | R medio | R total | % R>0 |")
    L.append("|---|---|---|---|---|")
    for _, r in by_year(prod).iterrows():
        L.append(f"| {int(r.year)} | {int(r.n)} | {r.mean_R:+.3f} | {r.sum_R:+.1f} | {r.wr_pos*100:.0f}% |")
    L.append("")

    L.append("### Por grupo — holdout\n")
    L.append("| Grupo | n | R medio |")
    L.append("|---|---|---|")
    for g, d in hold.groupby("group"):
        L.append(f"| {g} | {len(d)} | {d['R_net'].mean():+.3f} |")
    L.append("")

    L.append("## B. Señal vs entradas aleatorias (mismo símbolo, año, riesgo en ATR y R:R)\n")
    L.append("Controla el sesgo de supervivencia: el universo se eligió en 2026 sabiendo qué subió. "
             "Si la estrategia no supera al null, el resultado viene del universo, no de la señal.\n")
    if not null.empty:
        L.append("| Periodo | n | Estrategia R bruto | Null R bruto | Diferencia | IC95 diferencia | P(dif≤0) |")
        L.append("|---|---|---|---|---|---|---|")
        for name, lo, hi in [("Holdout", "0000", CALIBRATION_START),
                             ("Calibración + vivo", CALIBRATION_START, "9999"), ("Todo", "0000", "9999")]:
            p = null[(null["sig_date"] >= lo) & (null["sig_date"] < hi)]
            d = summarize(p["R"] - p["null_R"])
            if not d.get("n"):
                continue
            L.append(f"| {name} | {d['n']} | {p['R'].mean():+.3f} | {p['null_R'].mean():+.3f} | {d['mean_R']:+.3f} | "
                     f"[{d['ci95_lo']:+.3f}, {d['ci95_hi']:+.3f}] | {d['p_mean_le_0']:.3f} |")
        L.append("")

    L.append("## C. Walk-forward (train 3 años → test 1 año, grid MIN_SCORE × MIN_RR)\n")
    L.append(f"Grid: MIN_SCORE {GRID_MIN_SCORE} × MIN_RR {GRID_MIN_RR}. Se elige la combinación con mayor R neto "
             f"medio en los 3 años previos (mín. {MIN_TRAIN_TRADES} trades cerrados antes del año de test).\n")
    L.append("| Año test | Elegido (score/RR) | R train | n test | R test | n prod | R prod (5.8/0.8) |")
    L.append("|---|---|---|---|---|---|---|")
    for _, r in picks.iterrows():
        L.append(f"| {int(r.test_year)} | {r.min_score}/{r.min_rr} | {r.train_mean_R:+.3f} | {int(r.test_n)} | "
                 f"{r.test_mean_R:+.3f} | {int(r.prod_test_n)} | {r.prod_test_mean_R:+.3f} |")
    L.append("")
    if not oos.empty:
        L.append("| Serie OOS concatenada | n | R medio | IC95 | P(media≤0) | % R>0 | Max DD (R) |")
        L.append("|---|---|---|---|---|---|---|")
        L.append(_fmt_sum("Walk-forward (reoptimizado)", summarize(oos["R_net"])))
        yrs = set(picks["test_year"])
        L.append(_fmt_sum("Prod congelado (mismos años)", summarize(prod[prod["sig_year"].isin(yrs)]["R_net"])))
        L.append("")

    L.append("### Estabilidad del grid (R neto medio, todo el histórico)\n")
    L.append("| MIN_SCORE \\ MIN_RR | " + " | ".join(str(x) for x in GRID_MIN_RR) + " |")
    L.append("|---|" + "---|" * len(GRID_MIN_RR))
    for s in GRID_MIN_SCORE:
        cells = []
        for rr in GRID_MIN_RR:
            d = combos[(s, rr)]
            cells.append(f"{d['R_net'].mean():+.3f} (n={len(d)})")
        L.append(f"| {s} | " + " | ".join(cells) + " |")
    L.append("")

    L.append("## Limitaciones\n")
    L.append("- **Survivorship:** universo de 46 símbolos elegido en 2026. Sesgo a favor de la estrategia en el holdout; la prueba B lo controla parcialmente.")
    L.append("- **Earnings:** yfinance devuelve un número limitado de fechas históricas; en los primeros años el filtro de earnings puede no aplicar (sesgo en contra: entran trades que en vivo se bloquearían).")
    L.append("- **Breadth:** XLRE (2015) y XLC (2018) no existen al inicio → breadth con menos ETFs en los primeros años.")
    L.append("- **Ajuste manual** (`market_context_stocks.json`) no es reproducible históricamente y no se aplica.")
    L.append("- Correlation guard aplicado por barra de señal (misma aproximación que backtest.py).")
    return "\n".join(L)


# ---------------------------------------------------------------------------

def main() -> None:
    p = argparse.ArgumentParser(description="Walk-forward / OOS validation")
    p.add_argument("--start", default="2010-01-01", help="Primer día de señal evaluado")
    p.add_argument("--k-null", type=int, default=20, help="Entradas aleatorias por trade (prueba B)")
    p.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    p.add_argument("--cache-dir", default=str(ROOT / ".wf_cache"))
    p.add_argument("--refresh", action="store_true", help="Re-descargar datos")
    p.add_argument("--outdir", default=str(ROOT / "backtest_output" / "walkforward"))
    a = p.parse_args()

    log.info("Params prod: MIN_SCORE=%s MIN_RR=%s VOL_HARD_GATE=%s RSI_MAX=%s CONF_BONUS=%s",
             bt.MIN_SCORE, bt.MIN_RR, bt.BREAKOUT_VOL_HARD_GATE, bt.BREAKOUT_RSI_MAX, bt.CONFLUENCE_BONUS)
    data = load_data(a.start, Path(a.cache_dir), a.refresh)
    data_path = Path(a.cache_dir) / f"data_{a.start}.pkl"
    symbols = list(data["symbols"])
    outdir = Path(a.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    combos: dict[tuple, pd.DataFrame] = {}
    with ProcessPoolExecutor(max_workers=a.jobs, initializer=_init_worker, initargs=(str(data_path),)) as pool:
        for s in GRID_MIN_SCORE:
            for rr in GRID_MIN_RR:
                t0 = time.time()
                combos[(s, rr)] = run_combo(pool, symbols, s, rr, a.start)
                log.info("combo score=%.1f rr=%.1f → %s trades (%.0fs)", s, rr, len(combos[(s, rr)]), time.time() - t0)
        prod = combos[(float(os.environ.get("MIN_SCORE", 5.8)), float(os.environ.get("MIN_RR", 0.8)))]
        log.info("Null de entradas aleatorias (K=%s)...", a.k_null)
        null = run_null(pool, prod, a.k_null)

    first_test = int(a.start[:4]) + TRAIN_YEARS
    last_year = int(prod["sig_year"].max())
    picks, oos = walk_forward(combos, first_test, last_year)

    prod.to_csv(outdir / "trades_prod_frozen.csv", index=False)
    null.to_csv(outdir / "null_random_entries.csv", index=False)
    picks.to_csv(outdir / "wf_picks.csv", index=False)
    if not oos.empty:
        oos.to_csv(outdir / "wf_oos_trades.csv", index=False)
    report = build_report(prod, null, picks, oos, a.start, combos)
    (outdir / "report.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
