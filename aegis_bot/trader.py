import logging
import MetaTrader5 as mt5

logger = logging.getLogger("AegisMain")

def calculate_lot_size(symbol: str, risk_percent: float, stop_loss_points: float) -> float:
    """
    Calculates dynamic lot size based on account equity, risk %, and SL distance in points.
    """
    account_info = mt5.account_info()
    symbol_info = mt5.symbol_info(symbol)

    if account_info is None or symbol_info is None:
        logger.error(f"Failed to fetch info for dynamic lot calculation on {symbol}. Falling back to 0.01.")
        return 0.01

    equity = account_info.equity
    risk_amount = equity * (risk_percent / 100.0)

    # Fetch symbol contract details
    point = symbol_info.point
    trade_tick_value = symbol_info.trade_tick_value
    volume_min = symbol_info.volume_min
    volume_max = symbol_info.volume_max
    volume_step = symbol_info.volume_step

    if stop_loss_points <= 0 or trade_tick_value <= 0:
        logger.warning(f"Invalid SL points ({stop_loss_points}) or tick value ({trade_tick_value}). Defaulting to min volume.")
        return volume_min

    # Risk per 1.0 lot for this SL distance
    risk_per_lot = stop_loss_points * trade_tick_value

    # Calculate raw lot size
    raw_lot = risk_amount / risk_per_lot

    # Round to the symbol's required volume step (e.g., 0.01)
    steps = raw_lot / volume_step
    calculated_lot = round(steps) * volume_step

    # Clamp lot size between broker min and max
    final_lot = max(volume_min, min(volume_max, calculated_lot))
    final_lot = round(final_lot, 2)

    logger.info(f"[{symbol}] Equity: ${equity:.2f} | Risk Amount ({risk_percent}%): ${risk_amount:.2f} | Calculated Lot: {final_lot}")
    return final_lot
# Example Usage inside your trade execution function:
symbol = "XAUUSD"
entry_price = mt5.symbol_info_tick(symbol).ask
stop_loss_price = entry_price - 2.00  # Example 200 points / $2.00 SL on Gold
sl_points = abs(entry_price - stop_loss_price) / mt5.symbol_info(symbol).point

# Dynamically calculate lot size risking 2% of account equity
lot_size = calculate_lot_size(symbol=symbol, risk_percent=2.0, stop_loss_points=sl_points)

request = {
    "action": mt5.TRADE_ACTION_DEAL,
    "symbol": symbol,
    "volume": lot_size,  # <-- Dynamic volume applied here
    "type": mt5.ORDER_TYPE_BUY,
    "price": entry_price,
    "sl": stop_loss_price,
    "tp": entry_price + 4.00,
    "deviation": 20,
    "magic": 123456,
    "comment": "Aegis Dynamic Lot",
    "type_time": mt5.ORDER_TIME_GTC,
    "type_filling": mt5.ORDER_FILLING_IOC,
}
