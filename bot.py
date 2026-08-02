import pandas as pd
import yfinance as yf
from db_engine import init_db, log_trade
from mt5_bridge import execute_demo_trade

# Multi-Asset Scanner Watchlist
SYMBOLS = ["EURUSD=X", "BTC-USD", "AAPL"]

def calculate_rsi(data, window=14):
    delta = data['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def run_aegis_engine():
    print("🤖 Launching Aegis Automated Multi-Asset Engine...")
    init_db()
    
    for symbol in SYMBOLS:
        print(f"\n--- Scanning Market: {symbol} ---")
        df = yf.download(symbol, period="5d", interval="15m", progress=False)
        
        if df.empty:
            print(f"⚠️ Unable to retrieve data for {symbol}")
            continue

        df['SMA10'] = df['Close'].rolling(window=10).mean()
        df['SMA30'] = df['Close'].rolling(window=30).mean()
        df['RSI'] = calculate_rsi(df)

        latest_price = float(df['Close'].iloc[-1])
        sma10 = float(df['SMA10'].iloc[-1])
        sma30 = float(df['SMA30'].iloc[-1])
        rsi = float(df['RSI'].iloc[-1])

        print(f"Price: ${latest_price:.2f} | RSI: {rsi:.1f} | SMA10: ${sma10:.2f} | SMA30: ${sma30:.2f}")

        # Tactical Trigger Conditions
        if sma10 > sma30 and rsi < 60:
            print(f"🚀 BULLISH ENTRY SIGNAL FOR {symbol}!")
            # Log to Cloud DB
            log_trade(symbol, "BUY", latest_price)
            # Execute on MT5 (For Forex Pairs like EURUSD)
            if "EURUSD" in symbol:
                execute_demo_trade("EURUSD", "BUY", volume=0.01)

        elif sma10 < sma30 or rsi > 70:
            print(f"🔻 BEARISH / EXIT SIGNAL FOR {symbol}!")
            log_trade(symbol, "SELL", latest_price)
            if "EURUSD" in symbol:
                execute_demo_trade("EURUSD", "SELL", volume=0.01)
        else:
            print(f"⚡ No strategy threshold crossed. Maintaining position.")

if __name__ == "__main__":
    run_aegis_engine()
