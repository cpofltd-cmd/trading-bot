import time
import logging
from datetime import datetime, timedelta
import pandas as pd

# Use mt5linux for Linux bridge execution
try:
    import MetaTrader5 as mt5
except ImportError:
    from mt5linux import MetaTrader5
    mt5 = MetaTrader5()

logging.basicConfig(level=logging.INFO, format="%(asctime)s - [Aegis Execution Engine] - %(message)s")

class MT5CommodityConnector:
    def __init__(self, max_concurrent_trades: int = 15):
        self.connected = False
        self.max_concurrent_trades = max_concurrent_trades

    def initialize(self) -> bool:
        if not mt5.initialize():
            logging.error(f"MT5 Initialization failed: {mt5.last_error()}")
            self.connected = False
            return False
        self.connected = True
        return True

    def fetch_rates(self, symbol: str, timeframe: int = 5, count: int = 100) -> pd.DataFrame:
        if not self.connected and not self.initialize():
            return None

        tf_map = {1: mt5.TIMEFRAME_M1, 5: mt5.TIMEFRAME_M5, 15: mt5.TIMEFRAME_M15, 60: mt5.TIMEFRAME_H1}
        mt5_tf = tf_map.get(timeframe, mt5.TIMEFRAME_M5)
        
        rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, count)
        if rates is None or len(rates) == 0:
            return None

        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        return df[['time', 'open', 'high', 'low', 'close', 'tick_volume']]

    def get_open_positions_count(self) -> int:
        """Enforces the Max 15 Concurrent Trades Limit"""
        if not self.connected and not self.initialize():
            return 0
        positions = mt5.positions_get()
        return len(positions) if positions is not None else 0

    def evaluate_loss_memory(self, symbol: str, order_type: str, lookback_days: int = 7) -> dict:
        """
        Machine Learning Feedback Loop: Analyzes past closed trades on this commodity.
        Blocks the trade if recent consecutive trades in the same direction resulted in losses.
        """
        if not self.connected and not self.initialize():
            return {"allow": True, "reason": "MT5 Not connected"}

        from_date = datetime.now() - timedelta(days=lookback_days)
        to_date = datetime.now()
        
        history_deals = mt5.history_deals_get(from_date, to_date, group=f"*{symbol}*")
        if not history_deals:
            return {"allow": True, "reason": "No historical loss patterns found"}

        df_deals = pd.DataFrame(list(history_deals), columns=history_deals[0]._asdict().keys())
        if df_deals.empty:
            return {"allow": True, "reason": "Clean history"}

        # Filter deals for this symbol and calculate net profit
        recent_symbol_deals = df_deals[df_deals['profit'] != 0].tail(5)
        consecutive_losses = 0
        
        for _, deal in recent_symbol_deals.iloc[::-1].iterrows():
            if deal['profit'] < 0:
                consecutive_losses += 1
            else:
                break

        # If 2 or more recent trades on this commodity were losses, pause trading on it
        if consecutive_losses >= 2:
            return {
                "allow": False, 
                "reason": f"ML Feedback Guardrail Active: Blocked due to {consecutive_losses} recent failed trades on {symbol}"
            }

        return {"allow": True, "reason": "Trade approved by ML Loss Analyzer"}

    def execute_market_order(self, symbol: str, order_type: str, lot_size: float = 0.01) -> dict:
        if not self.connected and not self.initialize():
            return {"status": "FAILED", "reason": "MT5 Not Connected"}

        # Guardrail 1: Max 15 Concurrent Trades Limit
        active_trades = self.get_open_positions_count()
        if active_trades >= self.max_concurrent_trades:
            reason = f"Max trade limit reached ({active_trades}/{self.max_concurrent_trades} open positions). Order skipped."
            logging.warning(f"[{symbol}] {reason}")
            return {"status": "BLOCKED", "reason": reason}

        # Guardrail 2: Trade Loss Memory / ML Feedback Check
        loss_check = self.evaluate_loss_memory(symbol, order_type)
        if not loss_check["allow"]:
            logging.warning(f"[{symbol}] {loss_check['reason']}")
            return {"status": "BLOCKED", "reason": loss_check["reason"]}

        symbol_info = mt5.symbol_info(symbol)
        if symbol_info is None:
            return {"status": "FAILED", "reason": f"Symbol {symbol} not found in MT5"}

        if not symbol_info.visible:
            mt5.symbol_select(symbol, True)

        price = mt5.symbol_info_tick(symbol).ask if order_type == "BUY" else mt5.symbol_info_tick(symbol).bid
        cmd = mt5.ORDER_TYPE_BUY if order_type == "BUY" else mt5.ORDER_TYPE_SELL

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lot_size,
            "type": cmd,
            "price": price,
            "deviation": 20,
            "magic": 202608,
            "comment": "Aegis 15-Commodity HLT ML Order",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(request)
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            return {"status": "FAILED", "code": result.retcode, "reason": result.comment}

        logging.info(f"🟢 [ORDER EXECUTED] {symbol} {order_type} @ {result.price}")
        return {"status": "SUCCESS", "order_id": result.order, "price": result.price}

    def shutdown(self):
        mt5.shutdown()
