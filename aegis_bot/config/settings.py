# aegis_bot/config/settings.py

# Telegram Alert & Control Configuration
TELEGRAM_BOT_TOKEN = "8667902480:AAHBffIZnRgJRSB1KDcmomQLM6lnAgClacY"  # Obtain via Telegram @BotFather
TELEGRAM_CHAT_ID = "8948384714"     # Obtain via Telegram @userinfobot

# Order Sizing & Timing Settings
DEFAULT_LOT_SIZE = 0.20
COMMODITY_SCAN_INTERVAL = 180  # 3 minutes in seconds
EQUITY_SCAN_INTERVAL = 86400    # 24 hours in seconds (Daily Scan)

# Instrument Lists (Symbol names must match your MT5 broker's exact market watch names)
COMMODITIES = ["XAUUSD", "XAGUSD", "WTI", "BRENT", "NGAS", "COPPER"]
LONG_TERM_EQUITIES = ["GOOGL", "TSLA", "SPCX", "META", "AAPL"]

# Asset Classification for Parallel Execution
VOLATILE_ASSETS = ["XAUUSD", "WTI", "TSLA", "SPCX"]
NON_VOLATILE_ASSETS = ["XAGUSD", "COPPER", "GOOGL", "META", "AAPL"]
