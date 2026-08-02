import os
import requests
import pandas as pd
import yfinance as yf
from paper_engine import init_db, execute_trade, get_portfolio_summary

SYMBOL = "AAPL"

def get_market_indicators(symbol):
    ticker = yf.Ticker(symbol)
    df = ticker.history(period="5d", interval="5m")
    
    if df.empty or len(df) < 14:
        return None
        
    df['SMA_10'] = df['Close'].rolling(window=10).mean()
    df['SMA_30'] = df['Close'].rolling(window=30).mean()
    
    delta = df['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['RSI'] = 100 - (100 / (1 + rs))
    
    latest = df.iloc[-1]
    previous = df.iloc[-2]
    
    return {
        "price": latest['Close'],
        "sma10": latest['SMA_10'],
        "sma30": latest['SMA_30'],
        "rsi": latest['RSI'],
        "prev_sma10": previous['SMA_10'],
        "prev_sma30": previous['SMA_30']
    }

def run_strategy_scan():
    print(f"--- Market Scan: {SYMBOL} ---")
    data = get_market_indicators(SYMBOL)
    
    if not data:
        print("Waiting for sufficient historical market data...")
        return

    price = data['price']
    rsi = data['rsi']
    sma10 = data['sma10']
    sma30 = data['sma30']
    
    print(f"Price: ${price:,.2f} | RSI: {rsi:.1f} | SMA10: ${sma10:,.2f} | SMA30: ${sma30:,.2f}")
    
    summary = get_portfolio_summary()
    has_position = any(p['symbol'] == SYMBOL for p in summary['positions'])
    
    bullish_cross = (data['prev_sma10'] <= data['prev_sma30']) and (sma10 > sma30)
    bearish_cross = (data['prev_sma10'] >= data['prev_sma30']) and (sma10 < sma30)
    
    if bullish_cross and rsi < 60 and not has_position:
        print("🎯 BULLISH SIGNAL! Executing BUY...")
        success, msg = execute_trade(symbol=SYMBOL, quantity=10, action="BUY")
        print(f"Result: {msg}")
        
    elif (bearish_cross or rsi > 70) and has_position:
        print("⚠️ BEARISH SIGNAL! Executing SELL...")
        qty = next(p['quantity'] for p in summary['positions'] if p['symbol'] == SYMBOL)
        success, msg = execute_trade(symbol=SYMBOL, quantity=qty, action="SELL")
        print(f"Result: {msg}")
        
    else:
        print("⚡ No strategy triggers met. Holding current state.")

if __name__ == "__main__":
    init_db(starting_cash=100000.0)
    print("🤖 Running Scheduled Paper Trading Scan...")
    run_strategy_scan()
