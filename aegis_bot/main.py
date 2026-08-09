import time
import requests
import pandas as pd
from datetime import datetime, timezone
from mt5linux import MetaTrader5

import trade_logger
import ml_filter
import news_filter

# ==========================================
# INSTANTIATE MT5LINUX CLIENT
# ==========================================
mt5 = MetaTrader5()

# ==========================================
# CONFIGURATION & TELEGRAM API CREDENTIALS
# ==========================================
TELEGRAM_TOKEN = "8667902480:AAHBffIZnRgJRSB1KDcmomQLM6lnAgClacY"
TELEGRAM_CHAT_ID = "8948384714"

MAGIC_NUMBER = 234567
MAX_OPEN_TRADES = 15  # Maximum concurrent trades allowed across account
LOT_SIZE = 0.01

# Expanded 20-Symbol Target Watchlist
SYMBOLS = [
    "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "EURGBP", "XAUUSD",
    "NZDUSD", "EURJPY", "GBPJPY", "AUDJPY", "EURAUD", "EURCAD", "GBPAUD", "GBPCHF",
    "BTCUSD", "US30", "NAS100", "USOUSD"
]

# Broker Alias Mapping (Resolves non-standard broker naming automatically)
SYMBOL_ALIASES = {
    "NAS100": ["NAS100", "US100", "USTECH", "USTECH100", "NDX", "NAS100.ecn"],
    "USOUSD": ["USOUSD", "USOIL", "WTI", "XTIUSD", "USCRUDE", "CRUDE", "BRENT"],
    "US30": ["US30", "DJ30", "USA30", "WALLSTREET", "US30.ecn"],
    "BTCUSD": ["BTCUSD", "BTC/USD", "BITCOIN"],
    "XAUUSD": ["XAUUSD", "GOLD"],
}


def send_telegram_alert(message: str):
    """Sends a markdown alert message via Telegram HTTP API."""
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "Markdown"
    }
    try:
        requests.post(url, json=payload, timeout=5)
    except Exception as e:
        print(f"[Telegram Error] Failed to send alert: {e}")


def initialize_mt5():
    """Initializes connection to MT5 via IPC bridge and sets up SQLite DB."""
    print("[Aegis] Initializing MT5 IPC connection...")
    if not mt5.initialize():
        print("[Aegis Error] Failed to initialize MT5 IPC link.")
        return False
        
    trade_logger.init_db()
    account_info = mt5.account_info()
    if account_info is not None:
        print(f"[Aegis] Connected | Account: {account_info.login} | Balance: ${account_info.balance:.2f}")
        send_telegram_alert(
            f"🤖 *Aegis Multi-Symbol Bot Online*\n"
            f"Account: `{account_info.login}`\n"
            f"Balance: `${account_info.balance:.2f}`\n"
            f"Max Trades: `{MAX_OPEN_TRADES}`"
        )
    return True


def verify_and_enable_symbols(symbol_list):
    """
    Verifies availability of each symbol in MT5 Market Watch.
    Checks aliases and wildcard matches if the exact target name isn't found.
    """
    active_list = []
    for sym in symbol_list:
        candidates = SYMBOL_ALIASES.get(sym, [sym])
        found_symbol = None

        for candidate in candidates:
            # Check direct exact match
            info = mt5.symbol_info(candidate)
            if info is not None:
                found_symbol = candidate
                break
            # Check wildcard group search (e.g. broker suffix like .m or .ecn)
            matched = mt5.symbols_get(group=f"*{candidate}*")
            if matched:
                found_symbol = matched[0].name
                break

        if found_symbol:
            info = mt5.symbol_info(found_symbol)
            if info and not info.visible:
                mt5.symbol_select(found_symbol, True)
            active_list.append(found_symbol)
        else:
            print(f"[Watchlist Warning] Symbol '{sym}' (and aliases) not found on broker server. Skipping.")

    return active_list


def is_forex_market_open() -> bool:
    """
    Checks if the Forex market is currently open.
    Forex closes Friday ~22:00 UTC and reopens Sunday ~22:00 UTC.
    """
    now = datetime.now(timezone.utc)
    weekday = now.weekday()  # 0=Monday ... 5=Saturday, 6=Sunday
    hour = now.hour

    if weekday == 5:  # Saturday
        return False
    if weekday == 4 and hour >= 22:  # Friday late evening
        return False
    if weekday == 6 and hour < 22:  # Sunday before open
        return False

    return True


def get_total_open_positions(magic_number: int) -> int:
    """Returns total open positions managed by Aegis across all symbols."""
    positions = mt5.positions_get()
    if positions is None:
        return 0
    return sum(1 for pos in positions if pos.magic == magic_number)


def has_open_position_for_symbol(symbol: str, magic_number: int) -> bool:
    """Checks if Aegis currently holds an open position for a given symbol."""
    positions = mt5.positions_get(symbol=symbol)
    if positions is None:
        return False
    return any(pos.magic == magic_number for pos in positions)


def calculate_indicators(df):
    """Calculates EMA 14/50, RSI 14, and ATR 14."""
    df['ema_fast'] = df['close'].ewm(span=14, adjust=False).mean()
    df['ema_slow'] = df['close'].ewm(span=50, adjust=False).mean()
    df['ema_spread'] = df['ema_fast'] - df['ema_slow']
    
    # RSI 14
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))
    
    # ATR 14
    high_low = df['high'] - df['low']
    high_cp = (df['high'] - df['close'].shift()).abs()
    low_cp = (df['low'] - df['close'].shift()).abs()
    tr = pd.concat([high_low, high_cp, low_cp], axis=1).max(axis=1)
    df['atr'] = tr.rolling(window=14).mean()
    
    return df


def get_market_data(symbol, num_bars=100):
    """Fetches M15 market candles and calculates indicators."""
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M15, 0, num_bars)
    if rates is None or len(rates) < 50:
        return None
    df = pd.DataFrame(rates)
    return calculate_indicators(df)


def get_htf_trend(symbol, timeframe=mt5.TIMEFRAME_H1, num_bars=50):
    """Evaluates Higher Timeframe (HTF) trend direction on H1."""
    try:
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, num_bars)
        if rates is None or len(rates) < 50:
            return "NEUTRAL"
            
        df_htf = pd.DataFrame(rates)
        ema_fast_htf = df_htf['close'].ewm(span=20, adjust=False).mean().iloc[-1]
        ema_slow_htf = df_htf['close'].ewm(span=50, adjust=False).mean().iloc[-1]
        current_close = df_htf['close'].iloc[-1]
        
        if current_close > ema_fast_htf and ema_fast_htf > ema_slow_htf:
            return "BULLISH"
        elif current_close < ema_fast_htf and ema_fast_htf < ema_slow_htf:
            return "BEARISH"
        else:
            return "NEUTRAL"
            
    except Exception as e:
        print(f"[HTF Exception] Failed to calculate HTF for {symbol}: {e}")
        return "NEUTRAL"


def execute_trade(symbol: str, order_type: str, volume: float, ema_spread: float, rsi: float, atr: float, sl_points: int = 150, tp_points: int = 300):
    """Executes a trade order and dispatches a Telegram alert."""
    symbol_info = mt5.symbol_info(symbol)
    if symbol_info is None:
        print(f"[Aegis Error] Symbol {symbol} not found.")
        return False

    if not symbol_info.visible:
        mt5.symbol_select(symbol, True)

    point = symbol_info.point
    price = mt5.symbol_info_tick(symbol).ask if order_type == "BUY" else mt5.symbol_info_tick(symbol).bid
    
    sl = price - (sl_points * point) if order_type == "BUY" else price + (sl_points * point)
    tp = price + (tp_points * point) if order_type == "BUY" else price - (tp_points * point)
    trade_cmd = mt5.ORDER_TYPE_BUY if order_type == "BUY" else mt5.ORDER_TYPE_SELL

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": volume,
        "type": trade_cmd,
        "price": price,
        "sl": sl,
        "tp": tp,
        "deviation": 20,
        "magic": MAGIC_NUMBER,
        "comment": "Aegis ML News Bot",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    result = mt5.order_send(request)
    if result is not None and result.retcode == mt5.TRADE_RETCODE_DONE:
        print(f"[Aegis Executed] {order_type} on {symbol} @ {price:.5f}")
        send_telegram_alert(
            f"🚀 *Trade Executed*\n"
            f"Symbol: `{symbol}`\n"
            f"Type: `{order_type}`\n"
            f"Price: `{price:.5f}`\n"
            f"SL: `{sl:.5f}` | TP: `{tp:.5f}`"
        )
        return True
    else:
        err = result.retcode if result else "No Result"
        print(f"[Aegis Order Failed] {symbol} {order_type} | Retcode: {err}")
        return False


def main():
    if not initialize_mt5():
        return

    active_symbols = verify_and_enable_symbols(SYMBOLS)
    model = ml_filter.load_ml_model()
    print(f"[Aegis] Multi-Symbol Watchlist Active ({len(active_symbols)} symbols | Max Trades: {MAX_OPEN_TRADES})...")

    while True:
        try:
            # 1. Sync closed trade history to SQLite DB
            trade_logger.sync_closed_trades(mt5, days=30, cooldown_seconds=300)

            # 2. Check weekend market closure status
            if not is_forex_market_open():
                print("[Aegis] Weekend Pause: Markets are closed. Waiting for Sunday market open...")
                time.sleep(300)
                continue

            # 3. Enforce maximum open trade limit
            total_open = get_total_open_positions(MAGIC_NUMBER)
            if total_open >= MAX_OPEN_TRADES:
                print(f"[Aegis Cap] Reached max limit of {MAX_OPEN_TRADES} open trades across all symbols.")
                time.sleep(15)
                continue

            # 4. Scan active watchlist symbols
            for symbol in active_symbols:
                if has_open_position_for_symbol(symbol, MAGIC_NUMBER):
                    continue

                df = get_market_data(symbol)
                if df is None or len(df) < 2:
                    continue

                last_row = df.iloc[-1]
                prev_row = df.iloc[-2]

                fast_curr, slow_curr = last_row['ema_fast'], last_row['ema_slow']
                fast_prev, slow_prev = prev_row['ema_fast'], prev_row['ema_slow']

                ema_spread = float(last_row['ema_spread'])
                rsi = float(last_row['rsi'])
                atr = float(last_row['atr'])

                # Detect EMA crossover signals
                buy_signal = (fast_prev <= slow_prev) and (fast_curr > slow_curr)
                sell_signal = (fast_prev >= slow_prev) and (fast_curr < slow_curr)

                # Fetch HTF Trend (H1 Timeframe)
                htf_trend = get_htf_trend(symbol, timeframe=mt5.TIMEFRAME_H1)

                if buy_signal:
                    print(f"[Signal] BUY trigger on {symbol} | Spread: {ema_spread:.2f} | RSI: {rsi:.1f} | HTF: {htf_trend}")
                    
                    if htf_trend == "BULLISH":
                        if news_filter.is_high_impact_news_near(symbol, buffer_minutes=30):
                            print(f"[News Filter] Skipped BUY on {symbol} - High-impact economic event within window.")
                            continue

                        if ml_filter.is_signal_viable(model, "BUY", ema_spread, rsi, atr):
                            execute_trade(symbol, "BUY", LOT_SIZE, ema_spread, rsi, atr)
                        else:
                            print(f"[ML Filter] Blocked BUY on {symbol} - Pattern flagged as low probability.")
                    else:
                        print(f"[HTF Filter] BUY signal ignored on {symbol} - HTF trend is {htf_trend}")

                elif sell_signal:
                    print(f"[Signal] SELL trigger on {symbol} | Spread: {ema_spread:.2f} | RSI: {rsi:.1f} | HTF: {htf_trend}")
                    
                    if htf_trend == "BEARISH":
                        if news_filter.is_high_impact_news_near(symbol, buffer_minutes=30):
                            print(f"[News Filter] Skipped SELL on {symbol} - High-impact economic event within window.")
                            continue

                        if ml_filter.is_signal_viable(model, "SELL", ema_spread, rsi, atr):
                            execute_trade(symbol, "SELL", LOT_SIZE, ema_spread, rsi, atr)
                        else:
                            print(f"[ML Filter] Blocked SELL on {symbol} - Pattern flagged as low probability.")
                    else:
                        print(f"[HTF Filter] SELL signal ignored on {symbol} - HTF trend is {htf_trend}")

            time.sleep(10)

        except KeyboardInterrupt:
            print("[Aegis] Manual shutdown requested.")
            break
        except Exception as e:
            print(f"[Aegis Exception] Main loop error: {e}")
            time.sleep(10)

    mt5.shutdown()


if __name__ == "__main__":
    main()
