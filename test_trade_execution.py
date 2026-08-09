import numpy as np
import MetaTrader5 as mt5

# Initialize MT5 terminal
if not mt5.initialize():
    print("MT5 initialization failed. Error code:", mt5.last_error())
    exit()

account_info = mt5.account_info()
if account_info is None:
    print("Failed to get account info. Make sure MT5 is running and logged in.")
    mt5.shutdown()
    exit()

symbol = "EURUSD"
lot_size = 0.01

if not mt5.symbol_select(symbol, True):
    print(f"Failed to select {symbol}")
    mt5.shutdown()
    exit()

symbol_info = mt5.symbol_info(symbol)
if symbol_info is None:
    print(f"Failed to retrieve info for {symbol}")
    mt5.shutdown()
    exit()

# Detect broker's supported filling mode dynamically
filling_mode = symbol_info.filling_mode
if filling_mode & 1:  # FOK supported
    type_filling = mt5.ORDER_FILLING_FOK
elif filling_mode & 2:  # IOC supported
    type_filling = mt5.ORDER_FILLING_IOC
else:  # RETURN supported (default for Market Execution)
    type_filling = mt5.ORDER_FILLING_RETURN

order_type = mt5.ORDER_TYPE_BUY
price = mt5.symbol_info_tick(symbol).ask
margin = mt5.order_calc_margin(order_type, symbol, lot_size, price)

print("=" * 50)
print(f"Account Balance: {account_info.balance} {account_info.currency}")
print(f"Free Margin: {account_info.margin_free} {account_info.currency}")
print(f"Required Margin for {lot_size} lot {symbol}: {margin} {account_info.currency}")
print(f"Detected Symbol Filling Mode Flag: {filling_mode} -> Selected: {type_filling}")

point = symbol_info.point
sl = price - (200 * point)
tp = price + (400 * point)

request = {
    "action": mt5.TRADE_ACTION_DEAL,
    "symbol": symbol,
    "volume": lot_size,
    "type": order_type,
    "price": price,
    "sl": sl,
    "tp": tp,
    "deviation": 10,
    "magic": 100001,
    "comment": "Wine Python Test Trade",
    "type_time": mt5.ORDER_TIME_GTC,
    "type_filling": type_filling,
}

print("\nSending trade order...")
result = mt5.order_send(request)

if result.retcode != mt5.TRADE_RETCODE_DONE:
    print(f"Order failed! Retcode: {result.retcode}")
    print(f"Comment: {result.comment}")
    print(f"Result details: {result._asdict()}")
else:
    print("Order placed successfully!")
    print(f"Order Ticket: {result.order}")
    print(f"Execution Price: {result.price}")
    print(f"Volume Filled: {result.volume}")

mt5.shutdown()
print("=" * 50)
