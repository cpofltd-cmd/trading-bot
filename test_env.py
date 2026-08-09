import numpy as np
import MetaTrader5 as mt5

print("=" * 40)
print("NumPy Version:", np.__version__)

# Test complex math (previously triggered ucrtbase.dll crash)
z = np.array([1+2j, 3+4j])
print("Complex array real parts:", z.real)

# Test MT5 initialization
if not mt5.initialize():
    print("MT5 initialize() failed. Error:", mt5.last_error())
else:
    print("MT5 initialized successfully!")
    mt5.shutdown()
print("=" * 40)
