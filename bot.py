import os
import time
from datetime import datetime
import pandas as pd
import yfinance as yf
from paper_engine import init_db, execute_trade, get_portfolio_summary

# Target asset to trade (e.g. AAPL, MSFT, EURUSD=X, GC=F for Gold)
SYMBOL = "AAPL"
CHECK_INTERVAL_SECONDS = 60  # Check market every 60 seconds

def get_market_indicators(symbol):
    """Fetches historical price data and computes SMA & RSI."""
    ticker = yf.Ticker(symbol)
    df = ticker.history(period="5d", interval="5m")
    
    if df.empty or len(df) < 14:
        return None
        
    # Calculate 10-period and 30-period Simple Moving Averages
    df['SMA_10'] = df['Close'].rolling(window=10).mean()
    df['SMA_30'] = df['Close'].rolling(window=30).mean()
    
    # Calculate RSI (14)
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

def run_strategy_cycle():
    """Evaluates strategy rules and executes paper trades."""
    print(f"\n--- [{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Market Scan: {SYMBOL} ---")
    data = get_market_indicators(SYMBOL)
    
    if not data:
        print("Waiting for sufficient historical market data...")
        return

    price = data['price']
    rsi = data['rsi']
    sma10 = data['sma10']
    sma30 = data['sma30']
    
    print(f"Price: ${price:,.2f} | RSI: {rsi:.1f} | SMA10: ${sma10:,.2f} | SMA30: ${sma30:,.2f}")
    
    # Check open positions
    summary = get_portfolio_summary()
    has_position = any(p['symbol'] == SYMBOL for p in summary['positions'])
    
    # Strategy Rules:
    # BUY Signal: Bullish SMA crossover (SMA10 crosses above SMA30) AND RSI < 60
    bullish_cross = (data['prev_sma10'] <= data['prev_sma30']) and (sma10 > sma30)
    
    # SELL Signal: Bearish SMA crossover OR RSI Overbought (>70)
    bearish_cross = (data['prev_sma10'] >= data['prev_sma30']) and (sma10 < sma30)
    
    if bullish_cross and rsi < 60 and not has_position:
        print("🎯 BULLISH SIGNAL DETECTED! Executing BUY Order...")
        success, msg = execute_trade(symbol=SYMBOL, quantity=10, action="BUY")
        print(f"Result: {msg}")
        
    elif (bearish_cross or rsi > 70) and has_position:
        print("⚠️ BEARISH SIGNAL DETECTED! Executing SELL Order...")
        # Get position quantity
        qty = next(p['quantity'] for p in summary['positions'] if p['symbol'] == SYMBOL)
        success, msg = execute_trade(symbol=SYMBOL, quantity=qty, action="SELL")
        print(f"Result: {msg}")
        
    else:
        print("⚡ No strategy triggers met. Holding current state.")

if __name__ == "__main__":
    init_db(starting_cash=100000.0)
    print("🤖 Automated Strategy Engine Started!")
    
    while True:
        try:
            run_strategy_cycle()
            time.sleep(CHECK_INTERVAL_SECONDS)
        except KeyboardInterrupt:
            print("\nStopping bot process...")
            break
        except Exception as e:
            print(f"Error during execution cycle: {e}")
            time.sleep(10)
