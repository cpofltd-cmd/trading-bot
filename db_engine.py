import os
import psycopg2

# Set your DB Connection String (Store this securely in GitHub Secrets later!)
DB_URL = os.getenv("DATABASE_URL", "postgresql://postgres:password@db.supabase.co:5432/postgres")

def init_db():
    """Create persistent trades table in Postgres."""
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS trades (
            id SERIAL PRIMARY KEY,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            symbol VARCHAR(20),
            action VARCHAR(10),
            price NUMERIC,
            status VARCHAR(20)
        );
    """)
    conn.commit()
    cur.close()
    conn.close()

def log_trade(symbol, action, price):
    """Save trade history across cloud runs."""
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO trades (symbol, action, price, status) VALUES (%s, %s, %s, %s)",
        (symbol, action, price, "OPEN")
    )
    conn.commit()
    cur.close()
    conn.close()
    print(f"💾 Persistent DB Logged: {action} {symbol} at ${price}")
