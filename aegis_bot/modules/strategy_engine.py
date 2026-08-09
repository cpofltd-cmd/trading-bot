# aegis_bot/modules/strategy_engine.py
import numpy as np
import MetaTrader5 as mt5

class StrategyEngine:
    @staticmethod
    def calculate_ema(symbol: str, timeframe, period: int = 20) -> float:
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, period + 5)
        if rates is None or len(rates) < period:
            return 0.0
        closes = np.array([r['close'] for r in rates])
        
        weights = np.exp(np.linspace(-1., 0., period))
        weights /= weights.sum()
        ema = np.convolve(closes, weights, mode='full')[:len(closes)]
        return float(ema[-1])

    @staticmethod
    def evaluate_signal(symbol: str, timeframe) -> str:
        tick = mt5.symbol_info_tick(symbol)
        if not tick:
            return "HOLD"

        ema_val = StrategyEngine.calculate_ema(symbol, timeframe, 20)
        if ema_val == 0.0:
            return "HOLD"

        if tick.ask > ema_val:
            return "BUY"
        elif tick.bid < ema_val:
            return "SELL"
        return "HOLD"
