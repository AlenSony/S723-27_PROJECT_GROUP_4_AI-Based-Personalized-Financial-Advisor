# Market Regime (v2) & Opportunity Score (v1.1) Backtest Report

- **Generated at:** `2026-11-06T07:13:18.829688+00:00`
- **Sample Window:** `2020-11-09` to `2026-11-06` (1428 trading days, 68 monthly rebalances)
- **Universe Size:** 20 Nifty 50 stocks + `^NSEI` + `GOLDBEES.NS`

## 1. Regime Overlay vs Fixed Allocation (Moderate Profile)

| Strategy | CAGR (%) | Annualised Volatility (%) | Max Drawdown (%) | Return / Vol Ratio |
| :--- | ---: | ---: | ---: | ---: |
| **Fixed Moderate (55% Eq / 35% Debt / 10% Gold)** | 11.52% | 8.08% | -8.58% | 1.43 |
| **Regime-Adjusted Moderate (v2 + Hysteresis)** | 11.59% | 8.31% | -8.25% | 1.39 |
| **100% NIFTY 50 (`^NSEI`) Buy & Hold** | 12.47% | 14.16% | -17.23% | 0.88 |

### Regime Distribution Across 68 Rebalance Evaluations
- **Bear:** 8 months (11.8%)
- **Bull:** 38 months (55.9%)
- **Sideways:** 10 months (14.7%)
- **Uncertain:** 8 months (11.8%)
- **Volatile:** 4 months (5.9%)

## 2. Opportunity Score (v1.1) Cross-Sectional Quintile Spread (Price-Only Historical Signals)

> Note: Historical fundamentals (trailing P/E, YoY growth, D/E) are point-in-time in yfinance and cannot be reconstructed historically without look-ahead bias. This backtest evaluates the technical + relative-strength + drawdown components of Score v1.1 strictly out-of-sample.

| Horizon | Top Quintile (Q5) Mean Return | Bottom Quintile (Q1) Mean Return | Mean Q5 - Q1 Spread | Median Q5 - Q1 Spread | Q5 > Q1 Hit Rate |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **1-Month Forward (21D)** | +1.12% | +1.77% | -0.64% | -0.45% | 41.2% |
| **3-Month Forward (63D)** | +3.31% | +3.79% | -0.49% | -0.84% | 44.1% |

## 3. Limitations & Honest Interpretation Notes
- Transaction costs, STT, capital-gains taxes, and bid-ask slippage are not deducted.
- Universe survivorship bias: uses current Nifty 50 large-cap constituents over the historical window.
- This report is for model validation only and does not constitute investment advice.
