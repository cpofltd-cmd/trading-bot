import os
import pickle
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "logs" / "ml_model.pkl"

def load_ml_model():
    """Loads trained ML model if available, otherwise returns None."""
    if os.path.exists(MODEL_PATH):
        try:
            with open(MODEL_PATH, "rb") as f:
                print("[ML Filter] Loaded ML model successfully from disk.")
                return pickle.load(f)
        except Exception as e:
            print(f"[ML Filter Exception] Error loading model file: {e}")
            return None
    else:
        print("[ML Filter] No ML model file found. Running in standard strategy mode.")
        return None

def is_signal_viable(model, order_type, ema_spread, rsi, atr):
    """
    Evaluates if trade signal is viable according to ML model.
    If no model is loaded (model is None), defaults to True.
    """
    if model is None:
        return True

    try:
        type_val = 1 if order_type == "BUY" else 0
        features = [[type_val, float(ema_spread), float(rsi), float(atr)]]
        
        # Predict 1 for pass/viable, 0 for block
        if hasattr(model, "predict"):
            prediction = model.predict(features)
            return bool(prediction[0] == 1)
        return True
    except Exception as e:
        print(f"[ML Filter Exception] Signal check error: {e}")
        return True
