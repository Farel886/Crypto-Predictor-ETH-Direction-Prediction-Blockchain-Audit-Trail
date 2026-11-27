"""
ml/train.py
Latih XGBoost untuk prediksi arah (naik/turun) dari data OHLCV di Supabase.
Fitur: return, MA, volatility, volume + RSI 14 + MACD.
Usage: python ml/train.py ETH
       python ml/train.py BTC
       python ml/train.py SOL
"""
import sys
import os
import joblib
import pandas as pd
from xgboost import XGBClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.client import get_ohlcv

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
os.makedirs(MODEL_DIR, exist_ok=True)

LIMIT = 60000
HORIZON = 1
DEFAULT_TICKER = "ETH"


def load_data(ticker: str) -> pd.DataFrame:
    rows = get_ohlcv(ticker, limit=LIMIT, latest=False)
    if not rows:
        raise ValueError(f"Data OHLCV {ticker} kosong.")
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").set_index("timestamp")
    df = df[["open", "high", "low", "close", "volume"]].astype(float)
    print(f"Loaded {len(df)} baris {ticker} ({df.index.min()} s/d {df.index.max()})")
    return df


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # Return
    df["return_1"] = df["close"].pct_change(1)
    df["return_3"] = df["close"].pct_change(3)
    df["return_6"] = df["close"].pct_change(6)
    df["return_12"] = df["close"].pct_change(12)

    # Moving average
    df["ma_6"] = df["close"].rolling(6).mean()
    df["ma_12"] = df["close"].rolling(12).mean()
    df["ma_24"] = df["close"].rolling(24).mean()
    df["close_ma6_ratio"] = df["close"] / df["ma_6"]
    df["close_ma24_ratio"] = df["close"] / df["ma_24"]

    # Volatilitas
    df["volatility_6"] = df["return_1"].rolling(6).std()
    df["volatility_24"] = df["return_1"].rolling(24).std()

    # Volume
    df["volume_ma_6"] = df["volume"].rolling(6).mean()
    df["volume_ratio"] = df["volume"] / df["volume_ma_6"]

    # Range candle
    df["high_low_range"] = (df["high"] - df["low"]) / df["close"]
    df["close_open_range"] = (df["close"] - df["open"]) / df["open"]

    # RSI 14 (Wilder's smoothing)
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss
    df["rsi_14"] = 100 - (100 / (1 + rs))

    # MACD
    ema_fast = df["close"].ewm(span=12, min_periods=12, adjust=False).mean()
    ema_slow = df["close"].ewm(span=26, min_periods=26, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=9, min_periods=9, adjust=False).mean()
    df["macd"] = macd_line
    df["macd_signal"] = signal_line
    df["macd_hist"] = macd_line - signal_line

    return df


def add_label(df: pd.DataFrame, horizon: int = HORIZON) -> pd.DataFrame:
    df = df.copy()
    df["future_close"] = df["close"].shift(-horizon)
    df["label"] = (df["future_close"] > df["close"]).astype(int)
    return df


def main():
    ticker = sys.argv[1].upper() if len(sys.argv) > 1 else DEFAULT_TICKER
    model_path = os.path.join(MODEL_DIR, f"xgb_{ticker.lower()}_1h.pkl")

    df = load_data(ticker)
    df = add_features(df)
    df = add_label(df, HORIZON)

    feature_cols = [
        "return_1", "return_3", "return_6", "return_12",
        "close_ma6_ratio", "close_ma24_ratio",
        "volatility_6", "volatility_24",
        "volume_ratio", "high_low_range", "close_open_range",
        "rsi_14", "macd", "macd_signal", "macd_hist",
    ]
    df = df.dropna(subset=feature_cols + ["label"])
    print(f"Setelah drop NaN: {len(df)} baris")

    split_idx = int(len(df) * 0.8)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:]

    print(f"Train: {len(train_df)} ({train_df.index.min()} s/d {train_df.index.max()})")
    print(f"Test : {len(test_df)} ({test_df.index.min()} s/d {test_df.index.max()})")

    X_train = train_df[feature_cols].values
    y_train = train_df["label"].values
    X_test = test_df[feature_cols].values
    y_test = test_df["label"].values

    print("Training XGBoost...")
    model = XGBClassifier(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        objective="binary:logistic",
        eval_metric="logloss",
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    print(f"\nAkurasi test {ticker}: {acc:.4f}")
    print(classification_report(y_test, y_pred, target_names=["down", "up"]))
    print("Confusion matrix:")
    print(confusion_matrix(y_test, y_pred))

    print("\nFeature importance:")
    for name, imp in sorted(zip(feature_cols, model.feature_importances_), key=lambda x: -x[1]):
        print(f"  {name:25s}: {imp:.4f}")

    joblib.dump({
        "model": model,
        "feature_cols": feature_cols,
        "horizon": HORIZON,
        "ticker": ticker,
        "model_type": "xgboost",
        "train_end": train_df.index.max().isoformat(),
        "test_start": test_df.index.min().isoformat(),
        "test_end": test_df.index.max().isoformat(),
    }, model_path)
    print(f"\nModel disimpan ke: {model_path}")


if __name__ == "__main__":
    main()