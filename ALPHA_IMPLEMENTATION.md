# Alpha Score Implementation

## What Was Added

**Alpha** = Strategy's annualized excess return over NIFTY 50 benchmark

## Changes Made

### 1. Backend (app.py)
- Added alpha calculation in `/api/backtest` endpoint
- Compares strategy's annualized return vs NIFTY 50's annualized return over same period
- Formula: `alpha = strategy_annualized_return - benchmark_annualized_return`
- Works for both real backtest and demo mode

### 2. Frontend (static/app.js)
- Added alpha display logic in `displayBacktestResults()` function
- Color-coded: green if positive (beating market), red if negative

### 3. UI (templates/index.html)
- Added "Alpha (vs NIFTY 50)" metric card
- Changed metrics grid from 2 columns to 3 columns to fit 7 metrics cleanly

## How It Works

1. When backtest runs, it fetches NIFTY 50 data from `performance.csv` for the same date range
2. Calculates benchmark's annualized return using same formula as strategy
3. Alpha = Strategy Return - Benchmark Return
4. Positive alpha = Your ML model beats the market
5. Negative alpha = Market outperforms your strategy

## Example
- Strategy annualized return: 15.5%
- NIFTY 50 annualized return: 12.0%
- **Alpha: +3.5%** (You beat the market by 3.5% annually)

## What to Explain in Presentation

"We calculate **alpha** to measure our strategy's excess return over the NIFTY 50 benchmark. This tells us if our ML model is actually adding value beyond just holding the market index. Positive alpha means we're beating the market after accounting for the same time period and risk exposure."
