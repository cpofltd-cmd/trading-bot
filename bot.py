import pandas as pd
import yfinance as yf

# Watchlist: FX, Crypto, and Stocks
SYMBOLS = ["EURUSD=X", "BTC-USD", "AAPL"]

def calculate_rsi(data, window=14):
    delta = data['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def run_scan():
    print("🤖 Running Aegis Multi-Asset Scan...")
    
    for symbol in SYMBOLS:
        print(f"\n--- Market Scan: {symbol} ---")
        df = yf.download(symbol, period="5d", interval="15m", progress=False)
        
        if df.empty:
            print(f"⚠️ Could not fetch data for {symbol}")
            continue

        df['SMA10'] = df['Close'].rolling(window=10).mean()
        df['SMA30'] = df['Close'].rolling(window=30).mean()
        df['RSI'] = calculate_rsi(df)

        latest_price = float(df['Close'].iloc[-1])
        sma10 = float(df['SMA10'].iloc[-1])
        sma30 = float(df['SMA30'].iloc[-1])
        rsi = float(df['RSI'].iloc[-1])

        print(f"Price: ${latest_price:.2f} | RSI: {rsi:.1f} | SMA10: ${sma10:.2f} | SMA30: ${sma30:.2f}")

        # Signal Logic
        if sma10 > sma30 and rsi < 60:
            print(f"🚀 BUY SIGNAL DETECTED FOR {symbol}")
        elif sma10 < sma30 or rsi > 70:
            print(f"🔻 SELL / HOLD SIGNAL DETECTED FOR {symbol}")
        else:
            print(f"⚡ No strategy triggers met. Holding current state.")

if __name__ == "__main__":
    run_scan()
