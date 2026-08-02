import sqlite3
import yfinance as yf
from datetime import datetime

DB_NAME = "paper_trading.db"

def init_db(starting_cash=100000.0):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS account (
            id INTEGER PRIMARY KEY,
            cash REAL NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS positions (
            symbol TEXT PRIMARY KEY,
            quantity REAL NOT NULL,
            avg_price REAL NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            symbol TEXT NOT NULL,
            action TEXT NOT NULL,
            quantity REAL NOT NULL,
            price REAL NOT NULL,
            total REAL NOT NULL
        )
    """)
    cursor.execute("SELECT cash FROM account WHERE id = 1")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO account (id, cash) VALUES (1, ?)", (starting_cash,))
    conn.commit()
    conn.close()

def get_live_price(symbol: str) -> float:
    ticker = yf.Ticker(symbol)
    data = ticker.history(period="1d", interval="1m")
    if data.empty:
        raise ValueError(f"Could not fetch price for symbol '{symbol}'")
    return float(data['Close'].iloc[-1])

def execute_trade(symbol: str, quantity: float, action: str):
    action = action.upper()
    if action not in ["BUY", "SELL"]:
        raise ValueError("Action must be 'BUY' or 'SELL'")
        
    price = get_live_price(symbol)
    total_cost = price * quantity
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT cash FROM account WHERE id = 1")
    cash = cursor.fetchone()[0]
    
    if action == "BUY":
        if cash < total_cost:
            conn.close()
            return False, f"Insufficient funds! Needed ${total_cost:,.2f}, available ${cash:,.2f}"
            
        new_cash = cash - total_cost
        cursor.execute("UPDATE account SET cash = ? WHERE id = 1", (new_cash,))
        
        cursor.execute("SELECT quantity, avg_price FROM positions WHERE symbol = ?", (symbol,))
        row = cursor.fetchone()
        if row:
            curr_qty, curr_avg = row
            new_qty = curr_qty + quantity
            new_avg = ((curr_qty * curr_avg) + total_cost) / new_qty
            cursor.execute("UPDATE positions SET quantity = ?, avg_price = ? WHERE symbol = ?", (new_qty, new_avg, symbol))
        else:
            cursor.execute("INSERT INTO positions (symbol, quantity, avg_price) VALUES (?, ?, ?)", (symbol, quantity, price))
            
    elif action == "SELL":
        cursor.execute("SELECT quantity FROM positions WHERE symbol = ?", (symbol,))
        row = cursor.fetchone()
        if not row or row[0] < quantity:
            conn.close()
            return False, f"Insufficient shares to sell!"
            
        curr_qty = row[0]
        new_qty = curr_qty - quantity
        new_cash = cash + total_cost
        cursor.execute("UPDATE account SET cash = ? WHERE id = 1", (new_cash,))
        
        if new_qty == 0:
            cursor.execute("DELETE FROM positions WHERE symbol = ?", (symbol,))
        else:
            cursor.execute("UPDATE positions SET quantity = ? WHERE symbol = ?", (new_qty, symbol))

    cursor.execute(
        "INSERT INTO trades (timestamp, symbol, action, quantity, price, total) VALUES (?, ?, ?, ?, ?, ?)",
        (timestamp, symbol, action, quantity, price, total_cost)
    )
    conn.commit()
    conn.close()
    return True, f"Executed {action} {quantity} {symbol} @ ${price:,.2f} (Total: ${total_cost:,.2f})"

def get_portfolio_summary():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT cash FROM account WHERE id = 1")
    cash = cursor.fetchone()[0]
    cursor.execute("SELECT symbol, quantity, avg_price FROM positions")
    positions = cursor.fetchall()
    
    total_position_value = 0.0
    pos_details = []
    
    for symbol, qty, avg_price in positions:
        try:
            curr_price = get_live_price(symbol)
        except Exception:
            curr_price = avg_price
            
        market_val = qty * curr_price
        unrealized_pnl = market_val - (qty * avg_price)
        total_position_value += market_val
        pos_details.append({
            "symbol": symbol,
            "quantity": qty,
            "avg_price": avg_price,
            "current_price": curr_price,
            "pnl": unrealized_pnl
        })
        
    conn.close()
    return {
        "cash": cash,
        "position_value": total_position_value,
        "total_equity": cash + total_position_value,
        "positions": pos_details
    }
