"""
Flask Trading Strategy Dashboard
Main application with API endpoints
"""

from flask import Flask, render_template, request, jsonify
import pandas as pd
import numpy as np
from engine import TradingEngine
from data import load_performance_data, load_raw_data, get_stock_symbols, filter_data_by_symbols, filter_data_by_daterange, df_to_json_records
import traceback
from datetime import datetime, timedelta

app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False

# Initialize engine
try:
    engine = TradingEngine(model_path="model.pkl", scaler_path="scaler.pkl")
    print("[INFO] Model and scaler loaded successfully")
except Exception as e:
    print(f"[ERROR] Failed to load model: {e}")
    engine = None

# Load performance data
try:
    perf_df = load_performance_data("performance.csv")
    print(f"[INFO] Loaded {len(perf_df)} performance records")
except Exception as e:
    print(f"[ERROR] Failed to load performance data: {e}")
    perf_df = pd.DataFrame()

# Load raw data (cached)
try:
    raw_data = load_raw_data()
    if not raw_data.empty:
        print(f"[INFO] Loaded raw data: {len(raw_data)} records")
        all_symbols = get_stock_symbols(raw_data)
        print(f"[INFO] Available symbols: {len(all_symbols)}")
    else:
        print("[WARNING] Raw data not found or empty")
        raw_data = pd.DataFrame()
        all_symbols = []
except Exception as e:
    print(f"[ERROR] Failed to load raw data: {e}")
    raw_data = pd.DataFrame()
    all_symbols = []


# ================================
# ROUTES
# ================================

@app.route("/")
def index():
    """Serve main dashboard"""
    return render_template("index.html", symbols=all_symbols)


@app.route("/api/backtest", methods=["POST"])
def backtest_api():
    """
    Run backtest with custom parameters
    If raw data not available, returns demo data from performance.csv
    
    POST body:
    {
        "portfolio_size": 10,
        "buy_threshold": 0.45,
        "start_date": "2018-01-01",
        "end_date": "2021-12-31",
        "symbols": ["TCS", "INFY", ...]  // empty = use all
        "windows": {
            "return_5": 5,
            "return_20": 20,
            "ma_short": 20,
            "ma_long": 50,
            "volatility": 10
        }
    }
    """
    try:
        if not engine:
            return jsonify({"error": "Engine not loaded"}), 500
        
        params = request.json
        portfolio_size = int(params.get("portfolio_size", 10))
        buy_threshold = float(params.get("buy_threshold", 0.45))
        start_date = params.get("start_date", "2018-01-01")
        end_date = params.get("end_date", "2021-12-31")
        symbols = params.get("symbols", [])
        windows = params.get("windows", None)
        
        # Validate
        if portfolio_size < 1 or portfolio_size > 100:
            return jsonify({"error": "Portfolio size must be 1-100"}), 400
        if buy_threshold < 0 or buy_threshold > 1:
            return jsonify({"error": "Threshold must be 0-1"}), 400
        
        # If raw data not available, use demo data from performance.csv
        if raw_data.empty:
            return generate_demo_backtest(start_date, end_date, portfolio_size, buy_threshold)
        
        # Filter data
        df = raw_data.copy()
        if symbols and len(symbols) > 0:
            df = filter_data_by_symbols(df, symbols)
        df = filter_data_by_daterange(df, start_date, end_date)
        
        if df.empty:
            return jsonify({"error": "No data for selected filters"}), 400
        
        # Run backtest
        result = engine.backtest(
            df,
            split_date=start_date,
            portfolio_size=portfolio_size,
            buy_threshold=buy_threshold,
            windows=windows
        )
        
        cum_returns = result["cumulative_returns"]
        daily_returns = result["daily_returns"]
        df_result = result["dataframe"]
        
        # Format response
        cum_returns_list = [
            {"date": str(d.date()), "value": float(v)} 
            for d, v in cum_returns.items()
        ]
        
        daily_returns_list = [
            {"date": str(d.date()), "return": float(v)} 
            for d, v in daily_returns.items()
        ]
        
        # Final metrics
        final_value = cum_returns.iloc[-1] if len(cum_returns) > 0 else 1.0
        total_return = (final_value - 1) * 100
        
        # Annualized return
        days = (cum_returns.index[-1] - cum_returns.index[0]).days
        years = days / 365.0
        annualized = ((final_value ** (1/years)) - 1) * 100 if years > 0 else 0
        
        # Volatility
        volatility = daily_returns.std() * np.sqrt(252) * 100
        
        # Sharpe ratio (assuming 0% risk-free rate)
        sharpe = (daily_returns.mean() * 252) / (daily_returns.std() * np.sqrt(252)) if daily_returns.std() > 0 else 0
        
        # Max drawdown
        running_max = cum_returns.expanding().max()
        drawdown = (cum_returns - running_max) / running_max
        max_dd = drawdown.min() * 100
        
        # Alpha calculation (excess return vs NIFTY 50 benchmark)
        alpha = 0.0
        benchmark_return = 0.0
        if not perf_df.empty:
            # Get NIFTY data for the same date range
            nifty_data = perf_df[(perf_df["date"] >= pd.to_datetime(start_date)) & 
                                  (perf_df["date"] <= pd.to_datetime(end_date))].copy()
            if not nifty_data.empty and len(nifty_data) > 1:
                nifty_final = nifty_data["nifty"].iloc[-1]
                nifty_initial = nifty_data["nifty"].iloc[0]
                benchmark_final_value = nifty_final / nifty_initial
                benchmark_return = ((benchmark_final_value ** (1/years)) - 1) * 100 if years > 0 else 0
                alpha = annualized - benchmark_return
        
        return jsonify({
            "cumulative_returns": cum_returns_list,
            "daily_returns": daily_returns_list,
            "metrics": {
                "total_return": total_return,
                "annualized_return": annualized,
                "volatility": volatility,
                "sharpe_ratio": sharpe,
                "max_drawdown": max_dd,
                "final_value": final_value,
                "days": days,
                "alpha": alpha,
                "benchmark_return": benchmark_return
            }
        })
    
    except Exception as e:
        print(f"[ERROR] Backtest error: {e}")
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


def generate_demo_backtest(start_date, end_date, portfolio_size, buy_threshold):
    """Generate demo backtest using performance.csv data"""
    if perf_df.empty:
        return jsonify({"error": "No performance data available"}), 500
    
    df = perf_df.copy()
    df = df[(df["date"] >= pd.to_datetime(start_date)) & (df["date"] <= pd.to_datetime(end_date))]
    
    if df.empty:
        return jsonify({"error": "No data in date range"}), 400
    
    # Adjust strategy returns based on parameters
    # (Simplified: in real scenario would re-run backtest)
    strategy = df["strategy"].values
    daily_returns = np.diff(strategy, prepend=1) / strategy
    
    cum_returns = strategy
    
    # Format response
    cum_returns_list = [
        {"date": d.strftime("%Y-%m-%d"), "value": float(v)} 
        for d, v in zip(df["date"], cum_returns)
    ]
    
    daily_returns_list = [
        {"date": d.strftime("%Y-%m-%d"), "return": float(r)} 
        for d, r in zip(df["date"], daily_returns)
    ]
    
    # Calculate metrics
    final_value = cum_returns[-1] if len(cum_returns) > 0 else 1.0
    total_return = (final_value - 1) * 100
    
    days = (df["date"].iloc[-1] - df["date"].iloc[0]).days
    years = days / 365.0
    annualized = ((final_value ** (1/years)) - 1) * 100 if years > 0 else 0
    
    volatility = np.std(daily_returns) * np.sqrt(252) * 100
    sharpe = (np.mean(daily_returns) * 252) / (np.std(daily_returns) * np.sqrt(252)) if np.std(daily_returns) > 0 else 0
    
    running_max = np.maximum.accumulate(cum_returns)
    drawdown = (cum_returns - running_max) / running_max
    max_dd = np.min(drawdown) * 100
    
    # Alpha calculation for demo mode
    alpha = 0.0
    benchmark_return = 0.0
    if "nifty" in df.columns and len(df) > 1:
        nifty_values = df["nifty"].values
        nifty_final = nifty_values[-1]
        nifty_initial = nifty_values[0]
        benchmark_final_value = nifty_final / nifty_initial
        benchmark_return = ((benchmark_final_value ** (1/years)) - 1) * 100 if years > 0 else 0
        alpha = annualized - benchmark_return
    
    return jsonify({
        "cumulative_returns": cum_returns_list,
        "daily_returns": daily_returns_list,
        "metrics": {
            "total_return": total_return,
            "annualized_return": annualized,
            "volatility": volatility,
            "sharpe_ratio": sharpe,
            "max_drawdown": max_dd,
            "final_value": final_value,
            "days": days,
            "alpha": alpha,
            "benchmark_return": benchmark_return
        },
        "note": "Demo data from historical performance.csv"
    })


@app.route("/api/performance", methods=["GET"])
def get_performance_api():
    """Get historical performance data (strategy vs NIFTY 50)"""
    try:
        if perf_df.empty:
            return jsonify({"error": "Performance data not loaded"}), 500
        
        data = perf_df.copy()
        data["date"] = data["date"].dt.strftime("%Y-%m-%d")
        
        return jsonify({
            "data": data.to_dict(orient="records")
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/symbols", methods=["GET"])
def get_symbols_api():
    """Get list of available stock symbols"""
    return jsonify({
        "symbols": all_symbols,
        "count": len(all_symbols)
    })


@app.route("/api/predict/<symbol>", methods=["GET"])
def predict_single_api(symbol):
    """
    Get real-time prediction for a single stock
    Fetches latest data from yfinance
    """
    try:
        if not engine:
            return jsonify({"error": "Engine not loaded"}), 500
        
        import yfinance as yf
        
        # Fetch latest data from yfinance
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="60d")
        
        if hist.empty:
            return jsonify({"error": f"Symbol {symbol} not found or no data available"}), 404
        
        # Prepare dataframe
        hist = hist.reset_index()
        hist.columns = [col.lower() for col in hist.columns]
        hist['symbol'] = symbol.upper()
        
        # Rename to match expected format
        if 'date' not in hist.columns and 'index' in hist.columns:
            hist = hist.rename(columns={'index': 'date'})
        
        required_cols = ['date', 'symbol', 'open', 'high', 'low', 'close', 'volume']
        hist_cols = [col for col in required_cols if col in hist.columns or col.upper() in hist.columns]
        
        # Rename columns to match expected format
        rename_map = {}
        for col in hist.columns:
            if col.lower() == 'open':
                rename_map[col] = 'open'
            elif col.lower() == 'close':
                rename_map[col] = 'close'
            elif col.lower() == 'high':
                rename_map[col] = 'high'
            elif col.lower() == 'low':
                rename_map[col] = 'low'
            elif col.lower() == 'volume':
                rename_map[col] = 'volume'
        
        hist = hist.rename(columns=rename_map)
        
        # Prepare for prediction
        data_list = []
        for _, row in hist.iterrows():
            data_list.append({
                'Date': row['date'],
                'Symbol': symbol.upper(),
                'Open': row.get('open', 0),
                'High': row.get('high', 0),
                'Low': row.get('low', 0),
                'Close': row.get('close', 0),
                'Volume': row.get('volume', 0)
            })
        
        result = engine.predict_single_stock(data_list)
        
        return jsonify(result)
    
    except Exception as e:
        print(f"[ERROR] Predict error: {e}")
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/stock-signals/<symbol>", methods=["GET"])
def get_stock_signals_api(symbol):
    """
    Get price and feature signals for a specific stock
    For deep-dive analysis
    """
    try:
        if raw_data.empty:
            return jsonify({"error": "Data not loaded"}), 500
        
        # Get data
        symbol_df = raw_data[raw_data["Symbol"] == symbol.upper()].copy()
        if symbol_df.empty:
            return jsonify({"error": f"Symbol {symbol} not found"}), 404
        
        # Keep last 100 days
        symbol_df = symbol_df.sort_values("Date").tail(100)
        
        # Compute features
        symbol_df = engine.compute_features(symbol_df)
        symbol_df = engine.predict_probabilities(symbol_df)
        
        # Format response
        symbol_df["Date"] = symbol_df["Date"].dt.strftime("%Y-%m-%d")
        
        data = symbol_df[[
            "Date", "Close", "Volume",
            "Return_5", "Return_20", "MA_ratio", "Volatility", "Volume_spike", "Prob"
        ]].dropna()
        
        return jsonify({
            "symbol": symbol.upper(),
            "data": data.to_dict(orient="records")
        })
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/rankings/<date_str>", methods=["GET"])
def get_rankings_api(date_str):
    """
    Get stock rankings for a specific date
    """
    try:
        if raw_data.empty or not engine:
            return jsonify({"error": "Data not loaded"}), 500
        
        target_date = pd.to_datetime(date_str)
        
        # Filter data up to and including target date
        df = raw_data[raw_data["Date"] <= target_date].copy()
        
        # Keep last 60 days for feature calculation
        df = df[df["Date"] >= (target_date - timedelta(days=60))]
        
        if df.empty:
            return jsonify({"error": f"No data for date {date_str}"}), 404
        
        # Compute features and predictions
        df = engine.compute_features(df)
        df = engine.predict_probabilities(df)
        df = engine.rank_stocks(df, portfolio_size=10)
        
        # Get top 10 for target date
        df_date = df[df["Date"] == target_date].copy()
        if df_date.empty:
            return jsonify({"error": f"No trading data for {date_str}"}), 404
        
        top10 = df_date.nsmallest(10, "Rank")[["Symbol", "Prob", "Rank", "Close"]].sort_values("Rank")
        top10["Date"] = target_date.strftime("%Y-%m-%d")
        top10["Close"] = top10["Close"].astype(float)
        top10["Prob"] = top10["Prob"].astype(float)
        
        return jsonify({
            "date": target_date.strftime("%Y-%m-%d"),
            "rankings": top10.to_dict(orient="records")
        })
    
    except Exception as e:
        print(f"[ERROR] Rankings error: {e}")
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/health", methods=["GET"])
def health():
    """Health check"""
    return jsonify({
        "status": "ok",
        "engine": "loaded" if engine else "not loaded",
        "data_records": len(raw_data),
        "performance_records": len(perf_df),
        "symbols": len(all_symbols)
    })


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
