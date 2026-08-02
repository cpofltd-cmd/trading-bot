import os
import psycopg2

# Retrieves DATABASE_URL from environment variable
DB_URL = os.getenv("DATABASE_URL")

def get_connection():
    if not DB_URL:
        return None
    try:
        return psycopg2.connect(DB_URL)
    except Exception as e:
        print(f"⚠️ Cloud DB Connection Error: {e}")
        return None

def init_db():
    """Initializes schema on Supabase."""
    conn = get_connection()
    if not conn:
        print("⚠️ Running without persistent Cloud DB (Local only).")
        return
    
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS aegis_trades (
            id SERIAL PRIMARY KEY,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            symbol VARCHAR(20),
            action VARCHAR(10),
            price NUMERIC(12, 5),
            volume NUMERIC(6, 2),
            status VARCHAR(20)
        );
    """)
    conn.commit()
    cur.close()
    conn.close()
    print("✅ Persistent Cloud DB Initialized!")

def log_trade(symbol, action, price, volume=0.01):
    """Logs executed trades to persistent database."""
    conn = get_connection()
    if not conn:
        return
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO aegis_trades (symbol, action, price, volume, status) VALUES (%s, %s, %s, %s, %s)",
        (symbol, action, price, volume, "EXECUTED")
    )
    conn.commit()
    cur.close()
    conn.close()
    print(f"💾 Logged {action} trade for {symbol} at ${price} to Cloud DB!")

if __name__ == "__main__":
    init_db()
