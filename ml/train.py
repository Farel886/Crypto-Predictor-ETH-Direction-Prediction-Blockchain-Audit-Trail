"""
ml/train.py
Latih Random Forest untuk prediksi arah ETH (naik/turun) dari data OHLCV di Supabase.
Split berdasarkan waktu: 80% awal untuk training, 20% akhir untuk test.
Model yang disimpan HANYA dilatih dari 80% awal.
"""
import sys
import os
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.client import get_ohlcv

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
MODEL_PATH = os.path.join(MODEL_DIR, "rf_eth_1h.pkl")
os.makedirs(MODEL_DIR, exist_ok=True)

TICKER = "ETH"
LIMIT = 60000
HORIZON = 1


def load_data() -> pd.DataFrame:
    rows = get_ohlcv(TICKER, limit=LIMIT)
    if not rows:
        raise ValueError("Data OHLCV kosong. Jalankan download.py dulu.")
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").set_index("timestamp")
    df = df[["open", "high", "low", "close", "volume"]].astype(float)
    print(f"Loaded {len(df)} baris ({df.index.min()} s/d {df.index.max()})")
    return df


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


def add_label(df: pd.DataFrame, horizon: int = HORIZON) -> pd.DataFrame:
    df = df.copy()
    df["future_close"] = df["close"].shift(-horizon)
    df["label"] = (df["future_close"] > df["close"]).astype(int)
    return df


def main():
    df = load_data()
    df = add_features(df)
    df = add_label(df, HORIZON)

    feature_cols = [
        "return_1", "return_3", "return_6", "return_12",
        "close_ma6_ratio", "close_ma24_ratio",
        "volatility_6", "volatility_24",
        "volume_ratio", "high_low_range", "close_open_range",
    ]
    df = df.dropna(subset=feature_cols + ["label"])
    print(f"Setelah drop NaN: {len(df)} baris")

    # Split berdasarkan waktu: 80% awal train, 20% akhir test
    split_idx = int(len(df) * 0.8)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:]

    print(f"Train: {len(train_df)} ({train_df.index.min()} s/d {train_df.index.max()})")
    print(f"Test : {len(test_df)} ({test_df.index.min()} s/d {test_df.index.max()})")

    X_train = train_df[feature_cols].values
    y_train = train_df["label"].values
    X_test = test_df[feature_cols].values
    y_test = test_df["label"].values

    print("Training Random Forest...")
    model = RandomForestClassifier(
        n_estimators=200,
        max_depth=10,
        min_samples_leaf=20,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    print(f"\nAkurasi test (20% data terakhir): {acc:.4f}")
    print(classification_report(y_test, y_pred, target_names=["down", "up"]))
    print("Confusion matrix:")
    print(confusion_matrix(y_test, y_pred))

    print("\nFeature importance:")
    for name, imp in sorted(zip(feature_cols, model.feature_importances_), key=lambda x: -x[1]):
        print(f"  {name:25s}: {imp:.4f}")

    # Simpan model + batas waktu test (buat backtest)
    joblib.dump({
        "model": model,
        "feature_cols": feature_cols,
        "horizon": HORIZON,
        "ticker": TICKER,
        "train_end": train_df.index.max().isoformat(),
        "test_start": test_df.index.min().isoformat(),
        "test_end": test_df.index.max().isoformat(),
    }, MODEL_PATH)
    print(f"\nModel disimpan ke: {MODEL_PATH}")
    print(f"Periode test (buat backtest): {test_df.index.min()} s/d {test_df.index.max()}")


if __name__ == "__main__":
    main()