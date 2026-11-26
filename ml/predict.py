"""
ml/predict.py
Load model Random Forest, ambil data terbaru ETH dari Supabase,
prediksi arah (naik/turun), simpan hasil ke tabel model_predictions.
"""
import sys
import os
import joblib
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.client import get_ohlcv, insert_prediction

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "rf_eth_1h.pkl")
TICKER = "ETH"
MODEL_VERSION = "rf-v1"


def load_model():
    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError(
            f"Model tidak ditemukan di {MODEL_PATH}. Jalankan ml/train.py dulu."
        )
    bundle = joblib.load(MODEL_PATH)
    print(f"Model loaded: {bundle['ticker']} | horizon={bundle['horizon']}h | features={len(bundle['feature_cols'])}")
    return bundle


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["return_1"] = df["close"].pct_change(1)
    df["return_3"] = df["close"].pct_change(3)
    df["return_6"] = df["close"].pct_change(6)
    df["return_12"] = df["close"].pct_change(12)
    df["ma_6"] = df["close"].rolling(6).mean()
    df["ma_12"] = df["close"].rolling(12).mean()
    df["ma_24"] = df["close"].rolling(24).mean()
    df["close_ma6_ratio"] = df["close"] / df["ma_6"]
    df["close_ma24_ratio"] = df["close"] / df["ma_24"]
    df["volatility_6"] = df["return_1"].rolling(6).std()
    df["volatility_24"] = df["return_1"].rolling(24).std()
    df["volume_ma_6"] = df["volume"].rolling(6).mean()
    df["volume_ratio"] = df["volume"] / df["volume_ma_6"]
    df["high_low_range"] = (df["high"] - df["low"]) / df["close"]
    df["close_open_range"] = (df["close"] - df["open"]) / df["open"]
    return df


def main():
    bundle = load_model()
    model = bundle["model"]
    feature_cols = bundle["feature_cols"]

    # AMBIL DATA TERBARU
    rows = get_ohlcv(TICKER, limit=200, latest=True)
    if not rows:
        raise ValueError("Data OHLCV kosong.")
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").set_index("timestamp")
    df = df[["open", "high", "low", "close", "volume"]].astype(float)

    df = add_features(df)
    df = df.dropna(subset=feature_cols)
    if df.empty:
        raise ValueError("Data tidak cukup untuk menghitung fitur (butuh minimal 24 baris).")

    latest = df.iloc[-1]
    latest_ts = df.index[-1]
    X = latest[feature_cols].values.reshape(1, -1)

    proba = model.predict_proba(X)[0]
    p_down, p_up = float(proba[0]), float(proba[1])
    direction = "up" if p_up >= 0.5 else "down"
    probability = max(p_up, p_down)

    print(f"\n=== PREDIKSI {TICKER} ===")
    print(f"Timestamp data : {latest_ts}")
    print(f"Harga close    : {latest['close']:.2f}")
    print(f"P(up)          : {p_up:.4f}")
    print(f"P(down)        : {p_down:.4f}")
    print(f"Arah prediksi  : {direction.upper()} (confidence {probability:.2%})")

    saved = insert_prediction(
        ticker=TICKER,
        timestamp=latest_ts.isoformat(),
        predicted_direction=direction,
        probability=probability,
        model_version=MODEL_VERSION,
    )
    if saved:
        print(f"Prediksi disimpan ke Supabase (id={saved['id']})")
    else:
        print("Gagal menyimpan prediksi ke Supabase.")


if __name__ == "__main__":
    main()