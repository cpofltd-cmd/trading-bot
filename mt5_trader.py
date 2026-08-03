import os
from dotenv import load_dotenv
from mt5linux import MetaTrader5

load_dotenv()

mt5 = MetaTrader5(host="localhost", port=18812)

def connect_mt5():
    account = int(os.getenv("MT5_ACCOUNT", "0"))
    password = os.getenv("MT5_PASSWORD", "")
    server = os.getenv("MT5_SERVER", "")

    if not mt5.initialize(login=account, password=password, server=server):
        print(f"❌ MT5 initialization failed: {mt5.last_error()}")
        return False
    return True

def execute_order(symbol, action, volume=0.01, sl_pips=20, tp_pips=40):
    try:
        if not connect_mt5():
            return False

        symbol_info = mt5.symbol_info(symbol)
        if symbol_info is None:
            print(f"⚠️ Symbol {symbol} not found in MT5.")
            return False

        if not symbol_info.visible:
            if not mt5.symbol_select(symbol, True):
                print(f"⚠️ Symbol {symbol} enable failed.")
                return False

        point = symbol_info.point
        order_type = mt5.ORDER_TYPE_BUY if action == "BUY" else mt5.ORDER_TYPE_SELL
        price = mt5.symbol_info_tick(symbol).ask if action == "BUY" else mt5.symbol_info_tick(symbol).bid

        if action == "BUY":
            sl = price - (sl_pips * point * 10)
            tp = price + (tp_pips * point * 10)
        else:
            sl = price + (sl_pips * point * 10)
            tp = price - (tp_pips * point * 10)

        # Try execution across supported filling modes (FOK -> IOC -> RETURN)
        filling_modes = [
            mt5.ORDER_FILLING_FOK,
            mt5.ORDER_FILLING_IOC,
            mt5.ORDER_FILLING_RETURN
        ]

        result = None
        for fill_type in filling_modes:
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": volume,
                "type": order_type,
                "price": price,
                "sl": sl,
                "tp": tp,
                "deviation": 20,
                "magic": 234000,
                "comment": "Aegis Auto Trade",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": fill_type,
            }
            result = mt5.order_send(request)
            if result is not None and result.retcode == mt5.TRADE_RETCODE_DONE:
                break

        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            err_msg = result.comment if result else "No response"
            ret_code = result.retcode if result else "N/A"
            print(f"❌ Order failed: {err_msg} (Code {ret_code})")
            return False

        print(f"🚀 Order Executed Successfully! Ticket: {result.order}")
        return True
    except Exception as e:
        print(f"⚠️ MT5 Execution Error: {e}")
        return False
