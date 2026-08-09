import sqlite3
import os
import time
from pathlib import Path
from datetime import datetime, timedelta

# Set DB_PATH relative to the directory of trade_logger.py
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "logs" / "trades.db"

_LAST_SYNC_TIME = 0  # Cooldown tracker to prevent excessive IPC history queries

def init_db():
    """Initializes the database directory and tables."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Table for tracking closed trades and ML feedback
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS closed_trades (
            ticket INTEGER PRIMARY KEY,
            symbol TEXT NOT NULL,
            type TEXT NOT NULL,
            volume REAL NOT NULL,
            open_price REAL NOT NULL,
            close_price REAL NOT NULL,
            profit REAL NOT NULL,
            open_time TEXT,
            close_time TEXT,
            comment TEXT
        )
    """)
    
    conn.commit()
    conn.close()

def log_trade(ticket, symbol, trade_type, volume, open_price, close_price, profit, open_time, close_time, comment=""):
    """Inserts or updates a single trade entry in the database."""
    try:
        init_db()
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO closed_trades 
            (ticket, symbol, type, volume, open_price, close_price, profit, open_time, close_time, comment)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (ticket, symbol, trade_type, volume, open_price, close_price, profit, str(open_time), str(close_time), comment))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[TradeLogger Exception] Failed to log trade {ticket}: {e}")

def _get_remote_datetime(mt5):
    """Instantiates native datetime inside Wine Python via RPyC bridge to prevent type mismatch."""
    try:
        builtins = getattr(mt5, '__builtins__', None)
        if isinstance(builtins, dict) and '__import__' in builtins:
            return builtins['__import__']('datetime')
        elif builtins and hasattr(builtins, '__import__'):
            return builtins.__import__('datetime')
    except Exception:
        pass
    return None

def sync_closed_trades(mt5=None, days=30, cooldown_seconds=300, *args, **kwargs):
    """
    Syncs closed deals/trades from MT5 history into local SQLite.
    Includes a cooldown timer to prevent spamming IPC history requests.
    """
    global _LAST_SYNC_TIME
    
    # Skip if synced within the cooldown window
    current_time = time.time()
    if current_time - _LAST_SYNC_TIME < cooldown_seconds:
        return

    if mt5 is None and len(args) > 0:
        mt5 = args[0]

    if mt5 is None:
        return

    try:
        init_db()
        deals = None
        
        # Method 1: Create native Wine datetime objects remotely via RPyC
        remote_dt_module = _get_remote_datetime(mt5)
        if remote_dt_module:
            try:
                now_remote = remote_dt_module.datetime.now()
                from_remote = now_remote - remote_dt_module.timedelta(days=days)
                deals = mt5.history_deals_get(from_remote, now_remote)
            except Exception:
                deals = None

        # Method 2: Fallback to float Unix timestamps if Method 1 fails
        if deals is None:
            try:
                now_ts = float(datetime.now().timestamp())
                from_ts = float((datetime.now() - timedelta(days=days)).timestamp())
                deals = mt5.history_deals_get(from_ts, now_ts)
            except Exception:
                deals = None

        # Update last sync timestamp
        _LAST_SYNC_TIME = current_time

        if deals is None or len(deals) == 0:
            return

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        synced_count = 0

        for deal in deals:
            entry_type = getattr(deal, 'entry', None)
            if entry_type in (1, 2):  # DEAL_ENTRY_OUT or DEAL_ENTRY_INOUT
                ticket = getattr(deal, 'ticket', 0)
                symbol = getattr(deal, 'symbol', "UNKNOWN") or "UNKNOWN"
                
                deal_type_raw = getattr(deal, 'type', 0)
                trade_type = "SELL" if deal_type_raw == 1 else "BUY"
                
                volume = getattr(deal, 'volume', 0.0)
                close_price = getattr(deal, 'price', 0.0)
                profit = getattr(deal, 'profit', 0.0) + getattr(deal, 'swap', 0.0) + getattr(deal, 'commission', 0.0)
                
                deal_time_raw = getattr(deal, 'time', 0)
                close_time = datetime.fromtimestamp(deal_time_raw).strftime('%Y-%m-%d %H:%M:%S') if deal_time_raw else ""
                open_time = close_time
                
                comment = getattr(deal, 'comment', '')

                cursor.execute("""
                    INSERT OR REPLACE INTO closed_trades 
                    (ticket, symbol, type, volume, open_price, close_price, profit, open_time, close_time, comment)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (ticket, symbol, trade_type, volume, 0.0, close_price, profit, open_time, close_time, comment))
                
                synced_count += 1

        conn.commit()
        conn.close()
        
        if synced_count > 0:
            print(f"[TradeLogger] Synced {synced_count} historical trades from MT5 to SQLite.")
            
    except Exception as e:
        print(f"[TradeLogger Exception] Error during trade sync: {e}")
