"""
Data loading and utilities
"""

import pandas as pd
import os
from datetime import datetime


def load_performance_data(filepath="performance.csv"):
    """
    Load historical performance data (strategy vs NIFTY 50)
    
    Args:
        filepath: path to performance.csv
    
    Returns:
        DataFrame with columns [date, strategy, nifty]
    """
    if not os.path.exists(filepath):
        return pd.DataFrame(columns=["date", "strategy", "nifty"])
    
    df = pd.read_csv(filepath)
    df.columns = [col.lower() for col in df.columns]
    
    # Ensure date column exists
    if "date" not in df.columns:
        if "Date" in df.columns:
            df = df.rename(columns={"Date": "date"})
    
    # Convert to datetime
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")
    
    # Forward fill missing values
    df["strategy"] = df["strategy"].fillna(method='ffill')
    df["nifty"] = df["nifty"].fillna(method='ffill')
    
    df = df.dropna(subset=["strategy", "nifty"])
    
    return df


def load_raw_data(data_path=None):
    """
    Load raw stock data from CSV files
    Expects folder structure: data_path/SCRIP/*.csv
    
    Args:
        data_path: path to SCRIP folder (if None, tries to find it)
    
    Returns:
        DataFrame with columns [Date, Symbol, Open, High, Low, Close, Volume]
    """
    if data_path is None:
        # Try common paths
        common_paths = [
            "DATASET/RAW/Multistock/Datasets/SCRIP",
            "C:/Users/HIMANSHU/Desktop/Ml Project/DATASET/RAW/Multistock/Datasets/SCRIP",
        ]
        for p in common_paths:
            if os.path.exists(p):
                data_path = p
                break
    
    if data_path is None or not os.path.exists(data_path):
        return pd.DataFrame()
    
    all_files = []
    for root, dirs, files in os.walk(data_path):
        for file in files:
            if file.endswith(".csv"):
                full_path = os.path.join(root, file)
                all_files.append(full_path)
    
    df_list = []
    for file in all_files:
        try:
            df = pd.read_csv(file)
            df_list.append(df)
        except Exception as e:
            print(f"Error reading {file}: {e}")
    
    if not df_list:
        return pd.DataFrame()
    
    data = pd.concat(df_list, ignore_index=True)
    
    # Keep only required columns
    required_cols = ["Date", "Symbol", "Open", "High", "Low", "Close", "Volume"]
    available_cols = [col for col in required_cols if col in data.columns]
    data = data[available_cols]
    
    # Convert date
    data["Date"] = pd.to_datetime(data["Date"], errors='coerce')
    data = data.dropna(subset=["Date"])
    
    # Drop NaNs
    data = data.dropna()
    
    # Sort
    data = data.sort_values(by=["Symbol", "Date"])
    
    return data


def get_stock_symbols(df):
    """Get list of unique symbols from dataframe"""
    if df.empty:
        return []
    return sorted(df["Symbol"].unique().tolist()) if "Symbol" in df.columns else []


def filter_data_by_daterange(df, start_date=None, end_date=None):
    """Filter dataframe by date range"""
    if df.empty:
        return df
    
    df = df.copy()
    
    if "Date" in df.columns:
        date_col = "Date"
    elif "date" in df.columns:
        date_col = "date"
    else:
        return df
    
    if start_date:
        df = df[df[date_col] >= pd.to_datetime(start_date)]
    if end_date:
        df = df[df[date_col] <= pd.to_datetime(end_date)]
    
    return df


def filter_data_by_symbols(df, symbols=None):
    """Filter dataframe by symbol list"""
    if df.empty or symbols is None or len(symbols) == 0:
        return df
    
    if "Symbol" in df.columns:
        return df[df["Symbol"].isin(symbols)]
    return df


def get_latest_data(df, symbol=None, days=60):
    """
    Get latest N days of data for a symbol
    
    Args:
        df: DataFrame with Date and optional Symbol columns
        symbol: specific symbol to filter (if None, returns latest across all)
        days: number of recent days to fetch
    
    Returns:
        DataFrame
    """
    if df.empty:
        return df
    
    df = df.copy()
    
    if "Symbol" in df.columns and symbol:
        df = df[df["Symbol"] == symbol]
    
    if "Date" in df.columns:
        df = df.sort_values("Date")
    elif "date" in df.columns:
        df = df.sort_values("date")
    
    return df.tail(days)


def df_to_json_records(df, date_col="date"):
    """Convert dataframe to JSON-serializable records"""
    df = df.copy()
    
    # Convert date columns to string
    for col in df.columns:
        if "date" in col.lower() and hasattr(df[col], 'dt'):
            df[col] = df[col].dt.strftime("%Y-%m-%d")
    
    # Convert NaN to None
    df = df.where(pd.notna(df), None)
    
    return df.to_dict(orient="records")
