#!/usr/bin/env python3
"""
Aegis Market Regime Detector
Classifies market states into TRENDING, RANGING, or HIGH_VOL.
"""
import pandas as pd

class MarketRegimeDetector:
    def __init__(self, vol_mult=2.0):
        self.vol_mult = vol_mult

    def evaluate_regime(self, df):
        """Evaluates market state based on volatility and candle spreads."""
        if df is None or len(df) < 30:
            return "NORMAL"

        returns = df['close'].pct_change().dropna()
        current_vol = returns.tail(10).std()
        hist_vol = returns.std()

        # High Volatility Filter
        if current_vol > (hist_vol * self.vol_mult):
            return "HIGH_VOL"

        # Trend vs Range Check via ATR/Spread
        high_low = df['high'] - df['low']
        avg_range = high_low.rolling(14).mean().iloc[-1]
        recent_range = high_low.iloc[-1]

        if recent_range > (avg_range * 1.2):
            return "TRENDING"
        return "RANGING"
