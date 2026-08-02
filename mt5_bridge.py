from mt5linux import MetaTrader5 as mt5

def execute_mt5_trade(symbol="EURUSD", action="BUY", volume=0.01):
    mt5_conn = mt5()
    if not mt5_conn.initialize():
        print("❌ Could not connect to local MT5 terminal via Wine:", mt5_conn.last_error())
        return False

    order_type = mt5_conn.ORDER_TYPE_BUY if action.upper() == "BUY" else mt5_conn.ORDER_TYPE_SELL
    price = mt5_conn.symbol_info_tick(symbol).ask if action.upper() == "BUY" else mt5_conn.symbol_info_tick(symbol).bid

    request = {
        "action": mt5_conn.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": volume,
        "type": order_type,
        "price": price,
        "deviation": 20,
        "magic": 101010,
        "comment": "Aegis Bot Execution",
        "type_time": mt5_conn.ORDER_TIME_GTC,
        "type_filling": mt5_conn.ORDER_FILLING_IOC,
    }

    result = mt5_conn.order_send(request)
    if result.retcode == mt5_conn.TRADE_RETCODE_DONE:
        print(f"🎯 Order Placed on MT5! Ticket: {result.order}")
    else:
        print(f"❌ MT5 Order Failed: {result.comment}")

    mt5_conn.shutdown()
