import streamlit as st
import pandas as pd
import mt5linux

st.set_page_config(page_title="Aegis Trading Control", page_icon="🛡️", layout="wide")
st.title("🛡️ Aegis Command Center")

@st.cache_resource
def get_mt5_connection():
    try:
        mt5 = mt5linux.MetaTrader5(host='127.0.0.1', port=18812)
        if not mt5.initialize():
            return None
        return mt5
    except Exception:
        return None

mt5 = get_mt5_connection()

if mt5 is None:
    st.error("⚠️ MT5 Bridge server offline. Please start the mt5linux server on port 18812.")
else:
    acc = mt5.account_info()
    if acc:
        c1, c2, c3 = st.columns(3)
        c1.metric("Balance", f"${acc.balance:,.2f}")
        c2.metric("Equity", f"${acc.equity:,.2f}")
        c3.metric("Free Margin", f"${acc.margin_free:,.2f}")

    st.subheader("Active Positions")
    positions = mt5.positions_get()
    if positions:
        df = pd.DataFrame([p._asdict() for p in positions])
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No active positions.")
