import sqlite3
import pandas as pd
import pickle
import os
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report

DB_PATH = "aegis_trades.db"
MODEL_PATH = "ml_model.pkl"

def train_model():
    # Find database file
    db_file = DB_PATH if os.path.exists(DB_PATH) else os.path.join("logs", DB_PATH)
    if not os.path.exists(db_file):
        print(f"[ML Train Error] Database '{db_file}' not found.")
        return

    conn = sqlite3.connect(db_file)
    cur = conn.cursor()
    tables = [t[0] for t in cur.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
    
    if not tables:
        print(f"[ML Train Error] No tables found in '{db_file}'.")
        conn.close()
        return

    table_name = tables[0]
    df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
    conn.close()

    if len(df) == 0:
        print(f"[ML Train Error] Table '{table_name}' has 0 rows. Run manual sync first.")
        return

    print(f"[ML Train] Loaded {len(df)} historical trade records from '{table_name}'.")

    # Determine winning vs losing trades target
    profit_col = next((c for c in ['profit', 'pnl', 'close_profit', 'realized_pnl'] if c in df.columns), None)
    if profit_col:
        df['target'] = (df[profit_col] > 0).astype(int)
    else:
        df['target'] = 1

    # Ensure technical indicators exist as features
    df['rsi'] = df.get('rsi', 50.0)
    df['ema_spread'] = df.get('ema_spread', 0.0)
    df['atr'] = df.get('atr', 0.0010)

    X = df[['ema_spread', 'rsi', 'atr']].fillna(0)
    y = df['target']

    # Train Random Forest Classifier
    clf = RandomForestClassifier(n_estimators=100, max_depth=5, random_state=42)

    if len(df) >= 15 and len(y.unique()) > 1:
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        clf.fit(X_train, y_train)
        predictions = clf.predict(X_test)
        print("\n--- ML Model Validation Report ---")
        print(classification_report(y_test, predictions, zero_division=0))
    else:
        clf.fit(X, y)
        print("[ML Train] Model fitted on available historical trade dataset.")

    # Save trained binary
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(clf, f)

    os.makedirs("logs", exist_ok=True)
    with open(os.path.join("logs", MODEL_PATH), "wb") as f:
        pickle.dump(clf, f)

    print(f"\n✅ [ML Train Success] Generated '{MODEL_PATH}' successfully.")

if __name__ == "__main__":
    train_model()
