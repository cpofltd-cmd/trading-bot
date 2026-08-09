#!/usr/bin/env python3
import time
import requests
import pandas as pd
from datetime import datetime, timezone
from mt5linux import MetaTrader5

import trade_logger
import ml_filter
import news_filter
from risk_manager import ProRiskManager
from regime import MarketRegimeDetector

# ==========================================
# CLIENT & CREDENTIALS
# ==========================================
mt5 = MetaTrader5()

TELEGRAM_TOKEN = "8667902480:AAHBffIZnRgJRSB1KDcmomQLM6lnAgClacY"
TELEGRAM_CHAT_ID = "8948384714"

MAGIC_NUMBER = 234567
MAX_OPEN_TRADES = 15

SYMBOLS = [
    "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "EURGBP", "XAUUSD",
    "NZDUSD", "EURJPY", "GBPJPY", "AUDJPY", "EURAUD", "EURCAD", "GBPAUD", "GBPCHF",
    "BTCUSD", "US30", "NAS100", "USOUSD"
]

SYMBOL_ALIASES = {
    "NAS100": ["NAS100", "US100", "USTECH", "USTECH100", "NDX", "NAS100.ecn"],
    "USOUSD": ["USOUSD", "USOIL", "WTI", "XTIUSD", "USCRUDE", "CRUDE", "BRENT"],
    "US30": ["US30", "DJ30", "USA30", "WALLSTREET", "US30.ecn"],
    "BTCUSD": ["BTCUSD", "BTC/USD", "BITCOIN"],
    "XAUUSD": ["XAUUSD", "GOLD"],
}

# Instantiate Risk & Regime Controllers
risk_mgr = ProRiskManager(mt5_instance=mt5, max_daily_drawdown_pct=3.0, max_spread_pips=3.0)
regime_det = MarketRegimeDetector()


def send_telegram_alert(message: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "Markdown"}
    try:
        requests.post(url, json=payload, timeout=5)
    except Exception as e:
        print(f"[Telegram Error] {e}")


def initialize_mt5():
    print("[Aegis] Initializing MT5 IPC connection...")
    if not mt5.initialize():
        print("[Aegis Error] Failed to initialize MT5 IPC link.")
        return False
        
    trade_logger.init_db()
    risk_mgr.initialize_daily_balance()
    
    account_info = mt5.account_info()
    if account_info is not None:
        print(f"[Aegis] Connected | Account: {account_info.login} | Balance: ${account_info.balance:.2f}")
        send_telegram_alert(
            f"🤖 *Aegis Pro Trader Online*\n"
            f"Account: `{account_info.login}`\n"
            f"Balance: `${account_info.balance:.2f}`\n"
            f"Max Trades: `{MAX_OPEN_TRADES}`"
        )
    return True


def verify_and_enable_symbols(symbol_list):
    active_list = []
    for sym in symbol_list:
        candidates = SYMBOL_ALIASES.get(sym, [sym])
        found_symbol = None

        for candidate in candidates:
            info = mt5.symbol_info(candidate)
            if info is not None:
                found_symbol = candidate
                break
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
            print(f"[Watchlist Warning] '{sym}' not found on broker server. Skipping.")

    return active_list


def is_forex_market_open() -> bool:
    now = datetime.now(timezone.utc)
    weekday = now.weekday()
    hour = now.hour
    if weekday == 5 or (weekday == 4 and hour >= 22) or (weekday == 6 and hour < 22):
        return False
    return True


def get_total_open_positions(magic_number: int) -> int:
    positions = mt5.positions_get()
    return sum(1 for pos in positions if pos.magic == magic_number) if positions else 0


def has_open_position_for_symbol(symbol: str, magic_number: int) -> bool:
    positions = mt5.positions_get(symbol=symbol)
    return any(pos.magic == magic_number for pos in positions) if positions else False


def calculate_indicators(df):
    df['ema_fast'] = df['close'].ewm(span=14, adjust=False).mean()
    df['ema_slow'] = df['close'].ewm(span=50, adjust=False).mean()
    df['ema_spread'] = df['ema_fast'] - df['ema_slow']
    
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))
    
    high_low = df['high'] - df['low']
    high_cp = (df['high'] - df['close'].shift()).abs()
    low_cp = (df['low'] - df['close'].shift()).abs()
    tr = pd.concat([high_low, high_cp, low_cp], axis=1).max(axis=1)
    df['atr'] = tr.rolling(window=14).mean()
    return df


def get_market_data(symbol, num_bars=100):
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M15, 0, num_bars)
    if rates is None or len(rates) < 50:
        return None
    df = pd.DataFrame(rates)
    return calculate_indicators(df)


def get_htf_trend(symbol, timeframe=mt5.TIMEFRAME_H1, num_bars=50):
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
        return "NEUTRAL"
    except Exception:
        return "NEUTRAL"


def execute_trade(symbol: str, order_type: str, volume: float, sl_points: int = 150, tp_points: int = 300):
    symbol_info = mt5.symbol_info(symbol)
    if not symbol_info:
        return False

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
        "comment": "Aegis Pro Risk AI",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    result = mt5.order_send(request)
    if result and result.retcode == mt5.TRADE_RETCODE_DONE:
        print(f"[Aegis Executed] {order_type} {symbol} | Vol: {volume} @ {price:.5f}")
        send_telegram_alert(
            f"🚀 *Trade Executed*\nSymbol: `{symbol}` | Vol: `{volume}`\nType: `{order_type}` | Price: `{price:.5f}`"
        )
        return True
    return False


def main():
    if not initialize_mt5():
        return

    active_symbols = verify_and_enable_symbols(SYMBOLS)
    model = ml_filter.load_ml_model()
    print(f"[Aegis Pro] Watchlist Active ({len(active_symbols)} symbols | Max Trades: {MAX_OPEN_TRADES})...")

    while True:
        try:
            trade_logger.sync_closed_trades(mt5, days=30, cooldown_seconds=300)

            # 1. Circuit Breaker Guard
            is_halted, reason = risk_mgr.check_circuit_breaker()
            if is_halted:
                print(f"[Risk Safeguard] {reason}")
                time.sleep(300)
                continue

            # 2. Weekend Check
            if not is_forex_market_open():
                print("[Aegis] Weekend Pause: Markets closed. Waiting for open...")
                time.sleep(300)
                continue

            # 3. Max Trade Check
            if get_total_open_positions(MAGIC_NUMBER) >= MAX_OPEN_TRADES:
                time.sleep(15)
                continue

            # 4. Scan Symbols
            for symbol in active_symbols:
                if has_open_position_for_symbol(symbol, MAGIC_NUMBER):
                    continue

                if not risk_mgr.check_spread(symbol):
                    continue

                df = get_market_data(symbol)
                if df is None or len(df) < 2:
                    continue

                regime = regime_det.evaluate_regime(df)
                if regime == "HIGH_VOL":
                    continue

                last_row, prev_row = df.iloc[-1], df.iloc[-2]
                fast_curr, slow_curr = last_row['ema_fast'], last_row['ema_slow']
                fast_prev, slow_prev = prev_row['ema_fast'], prev_row['ema_slow']

                ema_spread = float(last_row['ema_spread'])
                rsi = float(last_row['rsi'])
                atr = float(last_row['atr'])

                buy_signal = (fast_prev <= slow_prev) and (fast_curr > slow_curr)
                sell_signal = (fast_prev >= slow_prev) and (fast_curr < slow_curr)
                htf_trend = get_htf_trend(symbol)

                # Position Sizing
                dynamic_lot = risk_mgr.calculate_atr_position_size(symbol, atr)

                if buy_signal and htf_trend == "BULLISH":
                    if not news_filter.is_high_impact_news_near(symbol, buffer_minutes=30):
                        if ml_filter.is_signal_viable(model, "BUY", ema_spread, rsi, atr):
                            execute_trade(symbol, "BUY", dynamic_lot)

                elif sell_signal and htf_trend == "BEARISH":
                    if not news_filter.is_high_impact_news_near(symbol, buffer_minutes=30):
                        if ml_filter.is_signal_viable(model, "SELL", ema_spread, rsi, atr):
                            execute_trade(symbol, "SELL", dynamic_lot)

            time.sleep(10)

        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"[Aegis Exception] {e}")
            time.sleep(10)

    mt5.shutdown()

if __name__ == "__main__":
    main()
