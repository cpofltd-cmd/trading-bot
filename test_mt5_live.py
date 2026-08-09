import numpy as np
import MetaTrader5 as mt5

print("=" * 50)
print("Initializing MT5 connection...")

# Connect to the MetaTrader 5 terminal
if not mt5.initialize():
    print("Failed to initialize MT5. Error code:", mt5.last_error())
    mt5.shutdown()
    exit()

# Fetch account details
account_info = mt5.account_info()
if account_info is not None:
    print(f"Connected to Account: {account_info.login}")
    print(f"Server: {account_info.server}")
    print(f"Balance: {account_info.balance} {account_info.currency}")
    print(f"Equity: {account_info.equity} {account_info.currency}")
    print(f"Leverage: 1:{account_info.leverage}")
else:
    print("Could not retrieve account info. Ensure MT5 is logged in.")

# Fetch live symbol tick data (e.g., EURUSD)
symbol = "EURUSD"
selected = mt5.symbol_select(symbol, True)

if selected:
    tick = mt5.symbol_info_tick(symbol)
    if tick is not None:
        print(f"\n--- Live Tick Data: {symbol} ---")
        print(f"Bid: {tick.bid}")
        print(f"Ask: {tick.ask}")
        print(f"Spread: {round((tick.ask - tick.bid) * 100000, 1)} points")
    else:
        print(f"Failed to get tick data for {symbol}")
else:
    print(f"Failed to select symbol {symbol} in MarketWatch")

# Verify NumPy array processing inside Wine
prices = np.array([tick.bid, tick.ask]) if tick else np.array([1.0, 1.1])
print(f"NumPy Mean Price: {np.mean(prices):.5f}")

mt5.shutdown()
print("=" * 50)
