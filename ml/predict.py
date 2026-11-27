"""
ml/predict.py
Load model XGBoost sesuai ticker, ambil data terbaru, prediksi, simpan ke Supabase.
Usage: python ml/predict.py ETH
       python ml/predict.py BTC
"""
import sys
import os
import joblib
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.client import get_ohlcv, insert_prediction

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
DEFAULT_TICKER = "ETH"
MODEL_VERSION = "xgb-v1"


def load_model(ticker: str):
    path = os.path.join(MODEL_DIR, f"xgb_{ticker.lower()}_1h.pkl")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Model tidak ditemukan di {path}. Jalankan ml/train.py {ticker} dulu.")
    bundle = joblib.load(path)
    print(f"Model loaded: {bundle['ticker']} | {bundle.get('model_type', 'rf')} | features={len(bundle['feature_cols'])}")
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

    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss
    df["rsi_14"] = 100 - (100 / (1 + rs))

    ema_fast = df["close"].ewm(span=12, min_periods=12, adjust=False).mean()
    ema_slow = df["close"].ewm(span=26, min_periods=26, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=9, min_periods=9, adjust=False).mean()
    df["macd"] = macd_line
    df["macd_signal"] = signal_line
    df["macd_hist"] = macd_line - signal_line

    return df


def main():
    ticker = sys.argv[1].upper() if len(sys.argv) > 1 else DEFAULT_TICKER
    bundle = load_model(ticker)
    model = bundle["model"]
    feature_cols = bundle["feature_cols"]

    rows = get_ohlcv(ticker, limit=200, latest=True)
    if not rows:
        raise ValueError(f"Data OHLCV {ticker} kosong.")
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").set_index("timestamp")
    df = df[["open", "high", "low", "close", "volume"]].astype(float)

    df = add_features(df)
    df = df.dropna(subset=feature_cols)
    if df.empty:
        raise ValueError("Data tidak cukup untuk menghitung fitur.")

    latest = df.iloc[-1]
    latest_ts = df.index[-1]
    X = latest[feature_cols].values.reshape(1, -1)

    proba = model.predict_proba(X)[0]
    p_down, p_up = float(proba[0]), float(proba[1])
    direction = "up" if p_up >= 0.5 else "down"
    probability = max(p_up, p_down)

    print(f"\n=== PREDIKSI {ticker} ===")
    print(f"Timestamp data : {latest_ts}")
    print(f"Harga close    : {latest['close']:.2f}")
    print(f"P(up)          : {p_up:.4f}")
    print(f"P(down)        : {p_down:.4f}")
    print(f"Arah prediksi  : {direction.upper()} (confidence {probability:.2%})")

    saved = insert_prediction(
        ticker=ticker,
        timestamp=latest_ts.isoformat(),
        predicted_direction=direction,
        probability=probability,
        model_version=MODEL_VERSION,
    )
    if saved:
        print(f"Prediksi disimpan ke Supabase (id={saved['id']})")
    else:
        print("Gagal menyimpan prediksi.")


if __name__ == "__main__":
    main()