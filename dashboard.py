import streamlit as st
import pandas as pd
import psycopg2
import os

st.set_page_config(page_title="Aegis Trading Terminal", layout="wide")

st.title("⚡ Aegis Quantitative Trading Control Center")

DB_URL = os.getenv("DATABASE_URL")

@st.cache_data(ttl=15)
def load_trade_data():
    if not DB_URL:
        return pd.DataFrame()
    try:
        conn = psycopg2.connect(DB_URL)
        df = pd.read_sql_query("SELECT * FROM aegis_trades ORDER BY timestamp DESC LIMIT 100;", conn)
        conn.close()
        return df
    except Exception as e:
        st.error(f"Error loading database: {e}")
        return pd.DataFrame()

data = load_trade_data()

# Metric Bar
col1, col2, col3 = st.columns(3)
col1.metric("Total Trades Logged", len(data) if not data.empty else 0)
col2.metric("Active Assets Tracked", "3 (EURUSD, BTC, AAPL)")
col3.metric("System Status", "🟢 Live Auto-Execution")

st.divider()

if not data.empty:
    st.subheader("📜 Recent Executed Orders")
    st.dataframe(data, use_container_width=True)

    st.subheader("📈 Trade Price Activity Timeline")
    st.line_chart(data, x="timestamp", y="price", color="symbol")
else:
    st.info("No trade data found in Cloud DB yet. Run `python bot.py` to trigger signals.")
