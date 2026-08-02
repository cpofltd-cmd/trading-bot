import pandas as pd
import yfinance as yf
from db_engine import init_db, log_trade
from mt5_bridge import execute_demo_trade

SYMBOLS = ["EURUSD=X", "BTC-USD", "AAPL"]

def calculate_rsi(data, window=14):
    delta = data['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def calculate_atr(df, window=14):
    high_low = df['High'] - df['Low']
    high_close = (df['High'] - df['Close'].shift()).abs()
    low_close = (df['Low'] - df['Close'].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return tr.rolling(window=window).mean()

def calculate_adx(df, window=14):
    plus_dm = df['High'].diff()
    minus_dm = df['Low'].diff()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)

    tr = calculate_atr(df, window)
    plus_di = 100 * (plus_dm.rolling(window).mean() / tr)
    minus_di = 100 * (minus_dm.rolling(window).mean() / tr)
    
    # Ensure denominator is not zero
    diff = (plus_di - minus_di).abs()
    total = plus_di + minus_di
    total = total.replace(0, 1e-9)
    
    dx = (diff / total) * 100
    return dx.rolling(window).mean()

def run_aegis_engine():
    print("🤖 Running Aegis Institutional Quantitative Engine...")
    init_db()
    
    for symbol in SYMBOLS:
        print(f"\n--- Multi-Factor Analysis: {symbol} ---")
        df = yf.download(symbol, period="5d", interval="15m", progress=False)
        
        if df.empty or len(df) < 30:
            print(f"⚠️ Insufficient bar data for {symbol}")
            continue

        # Clean MultiIndex columns from yfinance if present
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        df['SMA10'] = df['Close'].rolling(window=10).mean()
        df['SMA30'] = df['Close'].rolling(window=30).mean()
        df['RSI'] = calculate_rsi(df)
        df['ATR'] = calculate_atr(df)
        df['ADX'] = calculate_adx(df)

        price = float(df['Close'].iloc[-1])
        sma10 = float(df['SMA10'].iloc[-1])
        sma30 = float(df['SMA30'].iloc[-1])
        rsi = float(df['RSI'].iloc[-1])
        atr = float(df['ATR'].iloc[-1])
        adx = float(df['ADX'].iloc[-1])

        print(f"Price: ${price:.4f} | RSI: {rsi:.1f} | ADX: {adx:.1f} (Trend Strength) | ATR: {atr:.4f}")

        # Execution Rules
        if sma10 > sma30 and rsi < 60 and adx > 20:
            print(f"🚀 STRONG BULLISH SIGNAL: Entering BUY for {symbol}")
            log_trade(symbol, "BUY", price)
            if "EURUSD" in symbol:
                execute_demo_trade("EURUSD", "BUY", atr_value=atr)

        elif sma10 < sma30 and rsi > 40 and adx > 20:
            print(f"🔻 STRONG BEARISH SIGNAL: Entering SELL for {symbol}")
            log_trade(symbol, "SELL", price)
            if "EURUSD" in symbol:
                execute_demo_trade("EURUSD", "SELL", atr_value=atr)
        else:
            print("⚡ Filter state: Market is either non-trending (ADX <= 20) or neutral.")

if __name__ == "__main__":
    run_aegis_engine()
