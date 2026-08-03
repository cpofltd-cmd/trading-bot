import time
import datetime
import yfinance as yf
import intelligence  # Integrated Sentiment & Macro Engine

# -------------------------------------------------------------------
# SYMBOL MAPPINGS
# -------------------------------------------------------------------
YFINANCE_MAP = {
    "XAUUSD": "GC=F",     # Gold Futures
    "META":   "META",     # Meta Platforms (Facebook)
    "TSLA":   "TSLA",     # Tesla Motors
    "SPCX":   "SPCX",     # SpaceX
    "USOUSD": "CL=F",     # Crude Oil Futures
    "EURUSD": "EURUSD=X", # EUR/USD Spot Rate
    "GBPUSD": "GBPUSD=X", # GBP/USD Spot Rate
}

# -------------------------------------------------------------------
# ASSET CATEGORIES & INTERVAL CONFIGURATION
# -------------------------------------------------------------------
# Long-Term Investment Portfolio (Checked once every 24 Hours / Daily)
LONG_TERM_PORTFOLIO = ["XAUUSD", "META", "TSLA", "SPCX"]
LONG_TERM_LOT_SIZE = 0.05
DAILY_CHECK_SEC = 86400  

# Active Volatile Trading List (Checked every 15 Minutes)
ACTIVE_SWING_LIST = ["XAUUSD", "USOUSD", "EURUSD", "GBPUSD"]
SWING_LOT_SIZE = 0.05
SWING_CHECK_SEC = 900   # 15 minutes (900 seconds)

# State Trackers
holdings_summary = {symbol: 0.0 for symbol in LONG_TERM_PORTFOLIO}
last_daily_scan = 0


def get_market_data(symbol: str, period: str = "5d", interval: str = "1h"):
    yf_symbol = YFINANCE_MAP.get(symbol, symbol)
    try:
        df = yf.download(tickers=yf_symbol, period=period, interval=interval, progress=False)
        if df.empty:
            return None
        return df
    except Exception:
        return None


def run_daily_long_term_scan():
    """Engine A: Daily Accumulation Engine (Meta, Tesla, SpaceX, Gold)"""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n==================================================")
    print(f"🏛️  [Aegis Daily Portfolio Investment] {timestamp}")
    print(f"==================================================")

    for symbol in LONG_TERM_PORTFOLIO:
        print(f"📊 Accumulation Scan: {symbol}...")
        data = get_market_data(symbol, period="1mo", interval="1d")
        if data is None:
            continue

        latest_close = data['Close'].iloc[-1]
        if hasattr(latest_close, 'item'):
            latest_close = latest_close.item()
            
        print(f"   --> Current Price: ${latest_close:.2f}")

        # Macro Sentiment Filter
        is_favorable = intelligence.evaluate_trade_signal(symbol, "BUY")
        if is_favorable:
            print(f"   ✅ [LONG-TERM ACCUMULATE] Buying {LONG_TERM_LOT_SIZE} lots on {symbol}")
            holdings_summary[symbol] += LONG_TERM_LOT_SIZE
        else:
            print(f"   ⏸️  [HOLD] Sentiment unfavorable for {symbol}. Skipping accumulation.")

    print("\n--------------------------------------------------")
    print("📈 Aegis Long-Term Portfolio Holdings:")
    for asset, total in holdings_summary.items():
        print(f"   * {asset}: {total:.2f} total lots held")
    print("--------------------------------------------------\n")


def run_active_swing_scan():
    """Engine B: 15-Minute Swing Scanner (Gold, Oil, Active Forex)"""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"⚡ [Aegis 15-Min Swing Scan] {timestamp}")

    for symbol in ACTIVE_SWING_LIST:
        data = get_market_data(symbol, period="5d", interval="15m")
        if data is None:
            continue

        latest_close = data['Close'].iloc[-1]
        if hasattr(latest_close, 'item'):
            latest_close = latest_close.item()

        print(f"   🔍 {symbol} Price (15m): ${latest_close:.2f}")

        # Strategy logic check (Simulated Signal)
        proposed_signal = "BUY"
        if intelligence.evaluate_trade_signal(symbol, proposed_signal):
            print(f"   🎯 Aegis Validated: Executing Swing {proposed_signal} ({SWING_LOT_SIZE} lots) on {symbol}")


def main():
    global last_daily_scan
    print("--------------------------------------------------")
    print("🛡️  AEGIS DUAL-ENGINE TRADING SYSTEM STARTED")
    print("--------------------------------------------------")

    while True:
        try:
            current_time = time.time()

            # 1. Run Long-Term Engine once every 24 hours
            if current_time - last_daily_scan >= DAILY_CHECK_SEC:
                run_daily_long_term_scan()
                last_daily_scan = current_time

            # 2. Run Volatile Swing Engine every 15 minutes
            run_active_swing_scan()

            print(f"\n😴 Aegis sleeping for 15 minutes until next swing cycle...\n")
            time.sleep(SWING_CHECK_SEC)

        except KeyboardInterrupt:
            print("\n🛑 Aegis bot stopped manually by user.")
            break
        except Exception as e:
            print(f"⚠️ Loop error: {e}")
            time.sleep(10)


if __name__ == "__main__":
    main()
