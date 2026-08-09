# aegis_bot/core/mt5_interface.py
import MetaTrader5 as mt5
import logging

logger = logging.getLogger("AegisMT5")

class AegisMT5:
    def __init__(self):
        if not mt5.initialize():
            raise RuntimeError(f"MT5 Initialization failed: {mt5.last_error()}")

    def get_supported_filling_mode(self, symbol: str) -> int:
        info = mt5.symbol_info(symbol)
        if not info:
            return mt5.ORDER_FILLING_RETURN
        filling_mode = info.filling_mode
        if filling_mode & 1:
            return mt5.ORDER_FILLING_FOK
        elif filling_mode & 2:
            return mt5.ORDER_FILLING_IOC
        return mt5.ORDER_FILLING_RETURN

    def cancel_duplicate_trades(self, symbol: str):
        """Scans open positions for a symbol. If opposite BUY and SELL exist, closes both."""
        positions = mt5.positions_get(symbol=symbol)
        if not positions or len(positions) < 2:
            return

        has_buy = any(p.type == mt5.POSITION_TYPE_BUY for p in positions)
        has_sell = any(p.type == mt5.POSITION_TYPE_SELL for p in positions)

        if has_buy and has_sell:
            logger.warning(f"Conflicting BUY and SELL detected on {symbol}. Closing duplicates.")
            for pos in positions:
                self.close_position(pos.ticket)

    def close_position(self, ticket: int) -> bool:
        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            return False
        pos = positions[0]

        order_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY
        price = mt5.symbol_info_tick(pos.symbol).bid if order_type == mt5.ORDER_TYPE_SELL else mt5.symbol_info_tick(pos.symbol).ask

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": pos.symbol,
            "volume": pos.volume,
            "type": order_type,
            "position": pos.ticket,
            "price": price,
            "deviation": 10,
            "magic": 202608,
            "comment": "Aegis Duplicate Cleanup",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": self.get_supported_filling_mode(pos.symbol)
        }
        res = mt5.order_send(request)
        return res.retcode == mt5.TRADE_RETCODE_DONE

    def place_order(self, symbol: str, direction: str, lot_size: float = 0.20, sl_pips: int = 400, tp_pips: int = 800):
        if not mt5.symbol_select(symbol, True):
            logger.error(f"Failed to enable symbol: {symbol}")
            return None

        # Auto-clean active duplicate positions
        self.cancel_duplicate_trades(symbol)

        # Skip execution if an active order already exists
        existing = mt5.positions_get(symbol=symbol)
        if existing and len(existing) > 0:
            logger.info(f"Existing trade already active for {symbol}. Skipping entry.")
            return None

        tick = mt5.symbol_info_tick(symbol)
        info = mt5.symbol_info(symbol)
        if not tick or not info:
            logger.error(f"Could not retrieve tick prices for {symbol}")
            return None

        is_buy = direction.upper() == "BUY"
        order_type = mt5.ORDER_TYPE_BUY if is_buy else mt5.ORDER_TYPE_SELL
        price = tick.ask if is_buy else tick.bid
        point = info.point

        sl = price - (sl_pips * point) if is_buy else price + (sl_pips * point)
        tp = price + (tp_pips * point) if is_buy else price - (tp_pips * point)

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lot_size,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": 15,
            "magic": 202608,
            "comment": "Aegis Automated Order",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": self.get_supported_filling_mode(symbol)
        }

        res = mt5.order_send(request)
        if res.retcode == mt5.TRADE_RETCODE_DONE:
            logger.info(f"Order Executed: {symbol} {direction} @ {res.price}")
            return res
        else:
            logger.error(f"Order Execution Failed on {symbol}. Retcode: {res.retcode}")
            return None

    def update_sltp(self, ticket: int, sl: float, tp: float) -> bool:
        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            return False
        pos = positions[0]

        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": pos.symbol,
            "position": pos.ticket,
            "sl": sl,
            "tp": tp
        }
        res = mt5.order_send(request)
        return res.retcode == mt5.TRADE_RETCODE_DONE
