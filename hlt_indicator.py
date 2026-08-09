import pandas as pd
import numpy as np

class MultiAssetHLT:
    def __init__(self, lookback: int = 3):
        self.lookback = lookback

    def analyze_symbol(self, df: pd.DataFrame) -> dict:
        if df is None or len(df) < (self.lookback * 2 + 1):
            return {"status": "INSUFFICIENT_DATA", "structure": "N/A", "swing_high": 0.0, "swing_low": 0.0}

        df = df.copy()
        df['swing_high'] = np.nan
        df['swing_low'] = np.nan

        # Identify Swing Points
        for i in range(self.lookback, len(df) - self.lookback):
            high_window = df['high'].iloc[i - self.lookback : i + self.lookback + 1]
            if df['high'].iloc[i] == high_window.max():
                df.loc[df.index[i], 'swing_high'] = df['high'].iloc[i]

            low_window = df['low'].iloc[i - self.lookback : i + self.lookback + 1]
            if df['low'].iloc[i] == low_window.min():
                df.loc[df.index[i], 'swing_low'] = df['low'].iloc[i]

        recent_highs = df['swing_high'].dropna().tail(2).values
        recent_lows = df['swing_low'].dropna().tail(2).values

        if len(recent_highs) < 2 or len(recent_lows) < 2:
            return {"status": "NEUTRAL", "structure": "BUILDING_STRUCTURE", "swing_high": 0.0, "swing_low": 0.0}
