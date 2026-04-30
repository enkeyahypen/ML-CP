"""
ML Trading Strategy Engine
Handles feature engineering, predictions, backtesting with tweakable parameters
"""

import pandas as pd
import numpy as np
import joblib
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')


class TradingEngine:
    def __init__(self, model_path="model.pkl", scaler_path="scaler.pkl"):
        """Initialize engine with pre-trained model and scaler"""
        self.model = joblib.load(model_path)
        self.scaler = joblib.load(scaler_path)
        self.feature_names = ["Return_5", "Return_20", "MA_ratio", "Volatility", "Volume_spike"]

    def compute_features(self, df, windows=None):
        """
        Compute trading features from OHLCV data
        
        Args:
            df: DataFrame with columns [Date, Symbol, Open, High, Low, Close, Volume]
            windows: dict with keys 'return_5', 'return_20', 'ma_short', 'ma_long', 'volatility'
                    If None, uses defaults [5, 20, 20, 50, 10]
        
        Returns:
            df: DataFrame with feature columns added
        """
        if windows is None:
            windows = {
                'return_5': 5,
                'return_20': 20,
                'ma_short': 20,
                'ma_long': 50,
                'volatility': 10
            }
        
        df = df.copy()
        df = df.sort_values(by=["Symbol", "Date"])
        
        # 1. Returns
        df["Return_5"] = df.groupby("Symbol")["Close"].pct_change(windows['return_5'])
        df["Return_20"] = df.groupby("Symbol")["Close"].pct_change(windows['return_20'])
        
        # 2. Moving Averages
        df["MA_short"] = df.groupby("Symbol")["Close"].transform(
            lambda x: x.rolling(windows['ma_short']).mean()
        )
        df["MA_long"] = df.groupby("Symbol")["Close"].transform(
            lambda x: x.rolling(windows['ma_long']).mean()
        )
        df["MA_ratio"] = df["MA_short"] / df["MA_long"]
        
        # 3. Volatility
        df["Return_1"] = df.groupby("Symbol")["Close"].pct_change(1)
        df["Volatility"] = df.groupby("Symbol")["Return_1"].transform(
            lambda x: x.rolling(windows['volatility']).std()
        )
        
        # 4. Volume Spike
        df["Avg_Volume"] = df.groupby("Symbol")["Volume"].transform(
            lambda x: x.rolling(10).mean()
        )
        df["Volume_spike"] = df["Volume"] / df["Avg_Volume"]
        
        return df

    def predict_probabilities(self, df):
        """
        Add probability predictions to dataframe
        
        Args:
            df: DataFrame with feature columns
        
        Returns:
            df: DataFrame with 'Prob' column added
        """
        df = df.copy()
        df = df.dropna()
        
        features_df = df[self.feature_names]
        scaled = self.scaler.transform(features_df)
        df["Prob"] = self.model.predict_proba(scaled)[:, 1]
        
        return df

    def rank_stocks(self, df, portfolio_size=10):
        """
        Rank stocks by probability for each date and assign signals
        
        Args:
            df: DataFrame with Prob column
            portfolio_size: number of top stocks to pick each day
        
        Returns:
            df: DataFrame with Rank and Signal columns
        """
        df = df.copy()
        
        # Rank by probability (descending)
        df["Rank"] = df.groupby("Date")["Prob"].rank(ascending=False)
        
        # Signal: 1 if in top portfolio_size, 0 otherwise
        df["Signal"] = 0
        df.loc[df["Rank"] <= portfolio_size, "Signal"] = 1
        
        # Weight: equal weight among selected stocks
        df["Weight"] = df.groupby("Date")["Signal"].transform(
            lambda x: x / x.sum() if x.sum() > 0 else 0
        )
        
        return df

    def calculate_returns(self, df):
        """
        Calculate strategy returns from weights and future stock returns
        
        Args:
            df: DataFrame with Weight column
        
        Returns:
            cumulative_returns: Series indexed by Date
            daily_returns: Series of daily strategy returns
        """
        df = df.copy()
        df = df.sort_values(by=["Symbol", "Date"])
        
        # Future return (tomorrow's return for each stock)
        df["Return_1"] = df.groupby("Symbol")["Close"].pct_change(1)
        df["Future_Return"] = df.groupby("Symbol")["Return_1"].shift(-1)
        
        # Strategy return = weighted return
        df["Strategy_Return"] = df["Weight"] * df["Future_Return"]
        
        # Daily returns (sum across all stocks)
        daily_returns = df.groupby("Date")["Strategy_Return"].sum()
        daily_returns = daily_returns.fillna(0)
        
        # Cumulative returns
        cumulative = (1 + daily_returns).cumprod()
        
        return cumulative, daily_returns

    def backtest(self, df, split_date="2018-01-01", portfolio_size=10, buy_threshold=0.45, windows=None):
        """
        Full backtest pipeline
        
        Args:
            df: Raw OHLCV dataframe
            split_date: only backtest after this date (model trained before)
            portfolio_size: top N stocks to pick daily
            buy_threshold: probability threshold for trading signal
            windows: feature window config
        
        Returns:
            dict with strategy_returns, daily_returns, stock_rankings
        """
        # Filter test period
        df = df[df["Date"] >= split_date].copy()
        
        # Feature engineering
        df = self.compute_features(df, windows)
        
        # Predict
        df = self.predict_probabilities(df)
        
        # Rank
        df = self.rank_stocks(df, portfolio_size)
        
        # Apply threshold (optional: only trade if prob > threshold)
        df.loc[df["Prob"] < buy_threshold, "Signal"] = 0
        df["Weight"] = df.groupby("Date")["Signal"].transform(
            lambda x: x / x.sum() if x.sum() > 0 else 0
        )
        
        # Returns
        cumulative, daily = self.calculate_returns(df)
        
        return {
            "cumulative_returns": cumulative,
            "daily_returns": daily,
            "dataframe": df
        }

    def predict_single_stock(self, symbol_data):
        """
        Predict for a single stock (for real-time predictions)
        
        Args:
            symbol_data: dict with price/volume data and window config
        
        Returns:
            dict with probability and signal
        """
        # Ensure we have required data points
        if len(symbol_data) < 60:
            return {"error": "Insufficient data"}
        
        # Compute features
        df = pd.DataFrame(symbol_data)
        df = self.compute_features(df)
        
        # Get latest row
        latest = df.iloc[-1].dropna()
        
        if len(latest) < len(self.feature_names):
            return {"error": "Cannot compute features"}
        
        # Predict
        features = pd.DataFrame([latest[self.feature_names]])
        scaled = self.scaler.transform(features)
        prob = self.model.predict_proba(scaled)[0][1]
        
        return {
            "probability": float(prob),
            "signal": "BUY" if prob > 0.45 else "SELL",
            "features": {
                "Return_5": float(latest["Return_5"]) if "Return_5" in latest else None,
                "Return_20": float(latest["Return_20"]) if "Return_20" in latest else None,
                "MA_ratio": float(latest["MA_ratio"]) if "MA_ratio" in latest else None,
                "Volatility": float(latest["Volatility"]) if "Volatility" in latest else None,
                "Volume_spike": float(latest["Volume_spike"]) if "Volume_spike" in latest else None,
            }
        }
