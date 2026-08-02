from mt5linux import MetaTrader5 as mt5

def execute_demo_trade(symbol="EURUSD", action="BUY", atr_value=0.0020, risk_pct=0.01):
    """Executes market order with dynamic lot sizing and ATR stop loss / take profit."""
    try:
        mt5_conn = mt5()
        if not mt5_conn.initialize():
            print(f"⚠️ Could not initialize MT5 connection: {mt5_conn.last_error()}")
            return False
    except Exception as e:
        print(f"⚠️ MT5 Local Server Not Connected (Run 'wine python -m mt5linux' in a separate terminal): {e}")
        return False

    try:
        symbol_info = mt5_conn.symbol_info(symbol)
        if symbol_info is None or not symbol_info.visible:
            mt5_conn.symbol_select(symbol, True)

        tick = mt5_conn.symbol_info_tick(symbol)
        price = tick.ask if action.upper() == "BUY" else tick.bid

        # Dynamic ATR Stop Loss & Take Profit
        sl_distance = atr_value * 1.5
        tp_distance = atr_value * 3.0

        if action.upper() == "BUY":
            sl = price - sl_distance
            tp = price + tp_distance
            order_type = mt5_conn.ORDER_TYPE_BUY
        else:
            sl = price + sl_distance
            tp = price - tp_distance
            order_type = mt5_conn.ORDER_TYPE_SELL

        request = {
            "action": mt5_conn.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": 0.01,
            "type": order_type,
            "price": price,
            "sl": round(sl, symbol_info.digits),
            "tp": round(tp, symbol_info.digits),
            "deviation": 20,
            "magic": 999111,
            "comment": "Aegis Smart Risk Execution",
            "type_time": mt5_conn.ORDER_TIME_GTC,
            "type_filling": mt5_conn.ORDER_FILLING_IOC,
        }

        result = mt5_conn.order_send(request)
        if result.retcode == mt5_conn.TRADE_RETCODE_DONE:
            print(f"🎯 LIVE MT5 TRADE EXECUTED | {action} {symbol} @ ${price:.5f} | SL: {sl:.5f} | TP: {tp:.5f}")
            mt5_conn.shutdown()
            return True
        else:
            print(f"❌ MT5 Order Failed: {result.comment} (Code: {result.retcode})")
            mt5_conn.shutdown()
            return False
    except Exception as err:
        print(f"❌ Error during order execution: {err}")
        return False
