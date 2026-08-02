from mt5linux import MetaTrader5 as mt5

def execute_demo_trade(symbol="EURUSD", action="BUY", volume=0.01):
    """Executes a market order on MT5 Demo Account."""
    mt5_conn = mt5()
    
    # Initialize connection to local MT5
    if not mt5_conn.initialize():
        print(f"❌ Failed to connect to local MT5 Terminal: {mt5_conn.last_error()}")
        return False

    # Check symbol availability
    symbol_info = mt5_conn.symbol_info(symbol)
    if symbol_info is None:
        print(f"❌ Symbol {symbol} not found on MT5 broker terminal.")
        mt5_conn.shutdown()
        return False

    if not symbol_info.visible:
        mt5_conn.symbol_select(symbol, True)

    order_type = mt5_conn.ORDER_TYPE_BUY if action.upper() == "BUY" else mt5_conn.ORDER_TYPE_SELL
    price = mt5_conn.symbol_info_tick(symbol).ask if action.upper() == "BUY" else mt5_conn.symbol_info_tick(symbol).bid

    # Build market order request
    request = {
        "action": mt5_conn.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": volume,
        "type": order_type,
        "price": price,
        "deviation": 20,
        "magic": 999111,  # Aegis Bot ID
        "comment": "Aegis Demo Order Execution",
        "type_time": mt5_conn.ORDER_TIME_GTC,
        "type_filling": mt5_conn.ORDER_FILLING_IOC,
    }

    # Send order to MT5 Demo Account
    result = mt5_conn.order_send(request)
    
    if result.retcode == mt5_conn.TRADE_RETCODE_DONE:
        print(f"🎯 LIVE DEMO TRADE PLACED ON MT5! Ticket: #{result.order} | {action} {volume} Lot {symbol} @ {price}")
        mt5_conn.shutdown()
        return True
    else:
        print(f"❌ Order Execution Failed: {result.comment} (Code: {result.retcode})")
        mt5_conn.shutdown()
        return False
