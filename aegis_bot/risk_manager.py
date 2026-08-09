#!/usr/bin/env python3
"""
Aegis Pro Risk Manager
Handles Circuit Breakers (Daily Drawdown Safeguards), Spread Filtering,
and Volatility-Adjusted (ATR) Position Sizing.
"""
from mt5linux import MetaTrader5

class ProRiskManager:
    def __init__(self, mt5_instance, max_daily_drawdown_pct=3.0, max_spread_pips=3.0, risk_per_trade_pct=1.0):
        self.mt5 = mt5_instance
        self.max_daily_drawdown_pct = max_daily_drawdown_pct
        self.max_spread_pips = max_spread_pips
        self.risk_per_trade_pct = risk_per_trade_pct
        self.start_daily_balance = None

    def initialize_daily_balance(self):
        """Captures balance at start of trading day."""
        account = self.mt5.account_info()
        if account:
            self.start_daily_balance = account.balance
            print(f"[Risk Manager] Daily starting balance set to: ${self.start_daily_balance:.2f}")

    def check_circuit_breaker(self):
        """Halts trading if daily drawdown limit is reached."""
        account = self.mt5.account_info()
        if not account or not self.start_daily_balance:
            return False, "Account info unavailable"

        current_equity = account.equity
        drawdown = ((self.start_daily_balance - current_equity) / self.start_daily_balance) * 100.0

        if drawdown >= self.max_daily_drawdown_pct:
            return True, f"CIRCUIT BREAKER TRIGGERED: Daily Drawdown is {drawdown:.2f}% (Limit: {self.max_daily_drawdown_pct}%)"
        return False, "OK"

    def check_spread(self, symbol):
        """Returns True if spread is acceptable."""
        info = self.mt5.symbol_info(symbol)
        if not info:
            return False

        point = info.point
        if point == 0:
            return True

        spread_pips = info.spread * point * (100 if "JPY" in symbol else 10000)
        return spread_pips <= self.max_spread_pips

    def calculate_atr_position_size(self, symbol, atr_value, sl_multiplier=1.5):
        """Calculates dynamic lot size based on account balance risk and ATR."""
        account = self.mt5.account_info()
        info = self.mt5.symbol_info(symbol)

        if not account or not info or atr_value <= 0:
            return info.volume_min if info else 0.01

        risk_amount = account.balance * (self.risk_per_trade_pct / 100.0)
        sl_distance = atr_value * sl_multiplier
        tick_value = info.trade_tick_value

        if tick_value == 0 or sl_distance == 0:
            return info.volume_min

        raw_lots = risk_amount / (sl_distance * tick_value)
        step = info.volume_step if info.volume_step > 0 else 0.01
        lots = round(raw_lots / step) * step
        lots = max(info.volume_min, min(info.volume_max, lots))
        return round(lots, 2)
