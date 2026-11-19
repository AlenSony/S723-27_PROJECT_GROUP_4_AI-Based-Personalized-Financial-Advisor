"""
Backtest Script for Market Regime (v2) and Opportunity Score (v1.1).

Evaluates using 5–10 years of free yfinance historical data:
  (a) Regime allocation overlay vs fixed 60/30/10 Moderate allocation
      (CAGR, annualised volatility, max drawdown, Sharpe-like ratio).
  (b) Opportunity Score (v1.1) cross-sectional top-quintile (Q5) vs
      bottom-quintile (Q1) forward 1-month (21D) and 3-month (63D) returns.

Writes a transparent Markdown report to ``backend/data/backtest_report.md``
and prints it to stdout so results can be inspected honestly without
overfitting thresholds.

Usage (from backend/ with .venv active):
    python scripts/backtest_regime_score.py --years 7
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import math
from pathlib import Path
from statistics import mean, median, pstdev
import sys
from typing import Dict, List, Optional, Tuple

_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

import pandas as pd
import yfinance as yf

from app.services.market_regime import classify_market_regime
from app.services.portfolio_engine import compute_allocation
from app.services.scoring_engine import compute_opportunity_score
from app.services.technical_analysis import compute_all_indicators

BACKTEST_UNIVERSE = [
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS",
    "HINDUNILVR.NS", "ITC.NS", "SBIN.NS", "BHARTIARTL.NS", "LT.NS",
    "KOTAKBANK.NS", "AXISBANK.NS", "BAJFINANCE.NS", "MARUTI.NS", "ASIANPAINT.NS",
    "SUNPHARMA.NS", "TITAN.NS", "ULTRACEMCO.NS", "NTPC.NS", "POWERGRID.NS",
]
BENCHMARK = "^NSEI"
GOLD_PROXY = "GOLDBEES.NS"
DEBT_DAILY_RATE = (1.065 ** (1.0 / 252.0)) - 1.0  # ~6.5% p.a. liquid/T-bill proxy


def _max_drawdown(equity_curve: List[float]) -> float:
    peak = equity_curve[0]
    max_dd = 0.0
    for val in equity_curve:
        if val > peak:
            peak = val
        if peak > 0:
            dd = (val - peak) / peak
            if dd < max_dd:
                max_dd = dd
    return round(max_dd * 100.0, 2)


def _cagr(equity_curve: List[float], n_days: int) -> float:
    if not equity_curve or equity_curve[0] <= 0 or n_days <= 0:
        return 0.0
    years = n_days / 252.0
    if years <= 0:
        return 0.0
    return round(((equity_curve[-1] / equity_curve[0]) ** (1.0 / years) - 1.0) * 100.0, 2)


def _ann_vol(daily_returns: List[float]) -> float:
    if len(daily_returns) < 2:
        return 0.0
    return round(pstdev(daily_returns) * math.sqrt(252) * 100.0, 2)


def run_backtest(years: int = 7) -> str:
    period_str = f"{years}y"
    all_symbols = [BENCHMARK, GOLD_PROXY, *BACKTEST_UNIVERSE]
    print(f"Downloading {period_str} history for {len(all_symbols)} symbols via yfinance...")

    raw = yf.download(
        tickers=all_symbols,
        period=period_str,
        group_by="ticker",
        auto_adjust=True,
        threads=True,
        progress=False,
    )

    closes_df = pd.DataFrame()
    for sym in all_symbols:
        try:
            if sym in raw.columns.get_level_values(0):
                s = raw[sym]["Close"].dropna()
                if not s.empty:
                    closes_df[sym] = s
        except Exception:
            pass

    closes_df = closes_df.sort_index().ffill().dropna(subset=[BENCHMARK])
    dates = list(closes_df.index)
    if len(dates) < 320:
        raise RuntimeError(f"Insufficient historical bars downloaded ({len(dates)} bars).")

    equity_syms = [s for s in BACKTEST_UNIVERSE if s in closes_df.columns]
    print(f"Aligned {len(dates)} trading days across {len(equity_syms)} equity symbols.")

    # Monthly rebalance indices (every 21 trading days starting at index 252)
    rebalance_indices = list(range(252, len(dates) - 63, 21))

    fixed_curve = [100.0]
    regime_curve = [100.0]
    bench_curve = [100.0]
    fixed_rets: List[float] = []
    regime_rets: List[float] = []
    bench_rets: List[float] = []

    regime_counts: Dict[str, int] = {}
    prev_regime: Optional[str] = None
    eval_count: int = 0

    q5_fwd_1m: List[float] = []
    q1_fwd_1m: List[float] = []
    q5_fwd_3m: List[float] = []
    q1_fwd_3m: List[float] = []

    for step_i, idx in enumerate(rebalance_indices):
        bench_hist = closes_df[BENCHMARK].iloc[: idx + 1].tolist()
        bench_ind = compute_all_indicators(bench_hist)
        b_ret_3m = bench_ind.get("price_change_3m_pct")
        b_ret_6m = bench_ind.get("price_change_6m_pct")

        # Compute indicators & scores for each equity symbol at rebalance date
        above_200_flags: List[bool] = []
        scored_at_t: List[Tuple[str, float]] = []

        for sym in equity_syms:
            series = closes_df[sym].iloc[: idx + 1].dropna().tolist()
            if len(series) < 205:
                continue
            ind = compute_all_indicators(series)
            if ind.get("above_sma_200") is not None:
                above_200_flags.append(bool(ind["above_sma_200"]))
            sc = compute_opportunity_score(
                rsi_14=ind.get("rsi_14"),
                above_sma_50=ind.get("above_sma_50"),
                above_sma_200=ind.get("above_sma_200"),
                price_change_3m_pct=ind.get("price_change_3m_pct"),
                price_change_6m_pct=ind.get("price_change_6m_pct"),
                benchmark_return_3m_pct=b_ret_3m,
                benchmark_return_6m_pct=b_ret_6m,
                drawdown_52w_pct=ind.get("drawdown_52w_pct"),
            )
            if sc.get("total_score") is not None:
                scored_at_t.append((sym, float(sc["total_score"])))

        breadth_pct = (
            (sum(1 for f in above_200_flags if f) / len(above_200_flags) * 100.0)
            if above_200_flags else None
        )

        reg_info = classify_market_regime(
            bench_hist,
            breadth_above_sma200_pct=breadth_pct,
            previous_regime=prev_regime,
            consecutive_eval_count=eval_count,
        )
        prev_regime = reg_info["regime"]
        eval_count = reg_info.get("consecutive_eval_count", 1)
        regime_counts[prev_regime] = regime_counts.get(prev_regime, 0) + 1

        # Evaluate top quintile (Q5) vs bottom quintile (Q1) forward returns
        if len(scored_at_t) >= 5:
            scored_at_t.sort(key=lambda x: x[1])
            q_size = max(1, len(scored_at_t) // 5)
            bottom_syms = [s for s, _ in scored_at_t[:q_size]]
            top_syms = [s for s, _ in scored_at_t[-q_size:]]

            def _avg_fwd_return(syms: List[str], horizon: int) -> Optional[float]:
                rets = []
                for s in syms:
                    p0 = closes_df[s].iloc[idx]
                    p1 = closes_df[s].iloc[idx + horizon]
                    if p0 > 0 and pd.notna(p0) and pd.notna(p1):
                        rets.append((float(p1) - float(p0)) / float(p0) * 100.0)
                return mean(rets) if rets else None

            r_top_1m = _avg_fwd_return(top_syms, 21)
            r_bot_1m = _avg_fwd_return(bottom_syms, 21)
            if r_top_1m is not None and r_bot_1m is not None:
                q5_fwd_1m.append(r_top_1m)
                q1_fwd_1m.append(r_bot_1m)

            r_top_3m = _avg_fwd_return(top_syms, 63)
            r_bot_3m = _avg_fwd_return(bottom_syms, 63)
            if r_top_3m is not None and r_bot_3m is not None:
                q5_fwd_3m.append(r_top_3m)
                q1_fwd_3m.append(r_bot_3m)

        # Simulate daily portfolio returns over next 21 trading days
        alloc = compute_allocation(
            risk_category="Moderate",
            regime=reg_info["regime"],
            monthly_surplus=10000.0,
            emergency_fund_status="adequate",
            regime_confidence=reg_info.get("confidence_score"),
        )
        w_map = {a["asset_class"]: a["weight_pct"] / 100.0 for a in alloc["allocations"]}
        w_eq_regime = w_map.get("Large-Cap Equity", 0.40) + w_map.get("Mid/Small-Cap Equity", 0.15)
        w_debt_regime = w_map.get("Debt/Fixed Income", 0.35)
        w_gold_regime = w_map.get("Gold/Commodity", 0.10)

        # Fixed Moderate weights: 55% Equity, 35% Debt, 10% Gold
        w_eq_fixed, w_debt_fixed, w_gold_fixed = 0.55, 0.35, 0.10

        next_idx = rebalance_indices[step_i + 1] if (step_i + 1) < len(rebalance_indices) else (idx + 21)
        for d_i in range(idx + 1, min(next_idx + 1, len(dates))):
            b_prev = float(closes_df[BENCHMARK].iloc[d_i - 1])
            b_curr = float(closes_df[BENCHMARK].iloc[d_i])
            r_eq = (b_curr - b_prev) / b_prev if b_prev > 0 else 0.0

            if GOLD_PROXY in closes_df.columns:
                g_prev = float(closes_df[GOLD_PROXY].iloc[d_i - 1])
                g_curr = float(closes_df[GOLD_PROXY].iloc[d_i])
                r_gold = (g_curr - g_prev) / g_prev if (g_prev > 0 and pd.notna(g_prev) and pd.notna(g_curr)) else 0.0
            else:
                r_gold = DEBT_DAILY_RATE

            r_fixed = w_eq_fixed * r_eq + w_debt_fixed * DEBT_DAILY_RATE + w_gold_fixed * r_gold
            r_reg = w_eq_regime * r_eq + w_debt_regime * DEBT_DAILY_RATE + w_gold_regime * r_gold

            fixed_rets.append(r_fixed)
            regime_rets.append(r_reg)
            bench_rets.append(r_eq)

            fixed_curve.append(fixed_curve[-1] * (1.0 + r_fixed))
            regime_curve.append(regime_curve[-1] * (1.0 + r_reg))
            bench_curve.append(bench_curve[-1] * (1.0 + r_eq))

    n_sim_days = len(fixed_rets)
    spread_1m = [t - b for t, b in zip(q5_fwd_1m, q1_fwd_1m)]
    spread_3m = [t - b for t, b in zip(q5_fwd_3m, q1_fwd_3m)]
    hit_rate_1m = (sum(1 for s in spread_1m if s > 0) / len(spread_1m) * 100.0) if spread_1m else 0.0
    hit_rate_3m = (sum(1 for s in spread_3m if s > 0) / len(spread_3m) * 100.0) if spread_3m else 0.0

    report = f"""# Market Regime (v2) & Opportunity Score (v1.1) Backtest Report

- **Generated at:** `{datetime.now(tz=timezone.utc).isoformat()}`
- **Sample Window:** `{str(dates[252])[:10]}` to `{str(dates[-1])[:10]}` ({n_sim_days} trading days, {len(rebalance_indices)} monthly rebalances)
- **Universe Size:** {len(equity_syms)} Nifty 50 stocks + `{BENCHMARK}` + `{GOLD_PROXY}`

## 1. Regime Overlay vs Fixed Allocation (Moderate Profile)

| Strategy | CAGR (%) | Annualised Volatility (%) | Max Drawdown (%) | Return / Vol Ratio |
| :--- | ---: | ---: | ---: | ---: |
| **Fixed Moderate (55% Eq / 35% Debt / 10% Gold)** | {_cagr(fixed_curve, n_sim_days):.2f}% | {_ann_vol(fixed_rets):.2f}% | {_max_drawdown(fixed_curve):.2f}% | {(_cagr(fixed_curve, n_sim_days) / max(0.01, _ann_vol(fixed_rets))):.2f} |
| **Regime-Adjusted Moderate (v2 + Hysteresis)** | {_cagr(regime_curve, n_sim_days):.2f}% | {_ann_vol(regime_rets):.2f}% | {_max_drawdown(regime_curve):.2f}% | {(_cagr(regime_curve, n_sim_days) / max(0.01, _ann_vol(regime_rets))):.2f} |
| **100% NIFTY 50 (`^NSEI`) Buy & Hold** | {_cagr(bench_curve, n_sim_days):.2f}% | {_ann_vol(bench_rets):.2f}% | {_max_drawdown(bench_curve):.2f}% | {(_cagr(bench_curve, n_sim_days) / max(0.01, _ann_vol(bench_rets))):.2f} |

### Regime Distribution Across {len(rebalance_indices)} Rebalance Evaluations
{chr(10).join(f"- **{k}:** {v} months ({v / len(rebalance_indices) * 100:.1f}%)" for k, v in sorted(regime_counts.items()))}

## 2. Opportunity Score (v1.1) Cross-Sectional Quintile Spread (Price-Only Historical Signals)

> Note: Historical fundamentals (trailing P/E, YoY growth, D/E) are point-in-time in yfinance and cannot be reconstructed historically without look-ahead bias. This backtest evaluates the technical + relative-strength + drawdown components of Score v1.1 strictly out-of-sample.

| Horizon | Top Quintile (Q5) Mean Return | Bottom Quintile (Q1) Mean Return | Mean Q5 - Q1 Spread | Median Q5 - Q1 Spread | Q5 > Q1 Hit Rate |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **1-Month Forward (21D)** | {mean(q5_fwd_1m) if q5_fwd_1m else 0.0:+.2f}% | {mean(q1_fwd_1m) if q1_fwd_1m else 0.0:+.2f}% | {mean(spread_1m) if spread_1m else 0.0:+.2f}% | {median(spread_1m) if spread_1m else 0.0:+.2f}% | {hit_rate_1m:.1f}% |
| **3-Month Forward (63D)** | {mean(q5_fwd_3m) if q5_fwd_3m else 0.0:+.2f}% | {mean(q1_fwd_3m) if q1_fwd_3m else 0.0:+.2f}% | {mean(spread_3m) if spread_3m else 0.0:+.2f}% | {median(spread_3m) if spread_3m else 0.0:+.2f}% | {hit_rate_3m:.1f}% |

## 3. Limitations & Honest Interpretation Notes
- Transaction costs, STT, capital-gains taxes, and bid-ask slippage are not deducted.
- Universe survivorship bias: uses current Nifty 50 large-cap constituents over the historical window.
- This report is for model validation only and does not constitute investment advice.
"""
    out_path = _BACKEND_DIR / "data" / "backtest_report.md"
    out_path.write_text(report, encoding="utf-8")
    print(f"\nSaved report to {out_path}\n")
    print(report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backtest Regime v2 and Opportunity Score v1.1")
    parser.add_argument("--years", type=int, default=7, help="Years of history to fetch (5-10)")
    args = parser.parse_args()
    run_backtest(years=args.years)