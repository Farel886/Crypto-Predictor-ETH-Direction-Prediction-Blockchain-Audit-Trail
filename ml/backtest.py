"""
ml/backtest.py
Backtest walk-forward: hanya di periode test (20% terakhir),
eksekusi sinyal di bar berikutnya (close bar i+1), bukan bar i.
Bandingkan dengan buy-and-hold di periode yang sama.
"""
import sys
import os
import joblib
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.client import get_ohlcv

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "rf_eth_1h.pkl")
TICKER = "ETH"

INITIAL_CAPITAL = 1000.0
FEE_RATE = 0.001
BUY_THRESHOLD = 0.60
SELL_THRESHOLD = 0.40


def load_model():
    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError("Model tidak ditemukan. Jalankan ml/train.py dulu.")
    return joblib.load(MODEL_PATH)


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


def prob_to_signal(p_up: float) -> str:
    if p_up >= BUY_THRESHOLD:
        return "BUY"
    elif p_up <= SELL_THRESHOLD:
        return "SELL"
    return "WAIT"


def run_backtest(df: pd.DataFrame, model, feature_cols: list[str]):
    """
    Backtest dengan eksekusi di bar berikutnya.
    Sinyal dihitung dari bar i, eksekusi di close bar i+1.
    """
    print("Prediksi batch...")
    X_all = df[feature_cols].values
    p_up_all = model.predict_proba(X_all)[:, 1]
    print(f"Selesai prediksi {len(p_up_all)} baris.")

    capital = INITIAL_CAPITAL
    position = 0.0
    trades = []
    equity_curve = []

    for i in range(len(df) - 1):  # -1 karena eksekusi di bar i+1
        signal = prob_to_signal(float(p_up_all[i]))
        exec_price = float(df["close"].iloc[i + 1])  # eksekusi di bar berikutnya
        ts_exec = df.index[i + 1]

        if signal == "BUY" and position == 0.0 and capital > 0:
            position = (capital * (1 - FEE_RATE)) / exec_price
            capital = 0.0
            trades.append({"timestamp": ts_exec, "action": "BUY", "price": exec_price})
        elif signal == "SELL" and position > 0:
            capital = position * exec_price * (1 - FEE_RATE)
            position = 0.0
            trades.append({"timestamp": ts_exec, "action": "SELL", "price": exec_price, "capital": capital})

        equity = capital + position * exec_price
        equity_curve.append({"timestamp": ts_exec, "equity": equity})

    return pd.DataFrame(equity_curve).set_index("timestamp"), pd.DataFrame(trades)


def main():
    bundle = load_model()
    model = bundle["model"]
    feature_cols = bundle["feature_cols"]
    test_start = pd.to_datetime(bundle["test_start"])
    test_end = pd.to_datetime(bundle["test_end"])
    print(f"Periode test dari model: {test_start} s/d {test_end}")

    rows = get_ohlcv(TICKER, limit=60000, latest=False)
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").set_index("timestamp")
    df = df[["open", "high", "low", "close", "volume"]].astype(float)

    # Hitung fitur di SELURUH data dulu (biar rolling window nyambung),
    # baru potong ke periode test
    df = add_features(df)
    df = df.dropna(subset=feature_cols)
    df_test = df[(df.index >= test_start) & (df.index <= test_end)].copy()
    print(f"Data backtest (periode test): {len(df_test)} baris")

    if len(df_test) < 10:
        raise ValueError("Data test terlalu sedikit.")

    equity_df, trades_df = run_backtest(df_test, model, feature_cols)

    final_equity = float(equity_df["equity"].iloc[-1])
    strategy_return = (final_equity - INITIAL_CAPITAL) / INITIAL_CAPITAL * 100

    first_price = float(df_test["close"].iloc[0])
    last_price = float(df_test["close"].iloc[-1])
    bh_return = (last_price / first_price - 1) * 100

    n_trades = len(trades_df)
    n_buys = len(trades_df[trades_df["action"] == "BUY"]) if n_trades else 0
    n_sells = len(trades_df[trades_df["action"] == "SELL"]) if n_trades else 0

    print(f"\n=== HASIL BACKTEST {TICKER} (WALK-FORWARD) ===")
    print(f"Periode         : {df_test.index.min().date()} s/d {df_test.index.max().date()}")
    print(f"Modal awal      : {INITIAL_CAPITAL:.2f} USDT")
    print(f"Modal akhir     : {final_equity:.2f} USDT")
    print(f"Return strategi : {strategy_return:+.2f}%")
    print(f"Return buy&hold : {bh_return:+.2f}%")
    print(f"Selisih         : {strategy_return - bh_return:+.2f}%")
    print(f"Jumlah trade    : {n_trades} (BUY: {n_buys}, SELL: {n_sells})")

    equity_series = equity_df["equity"]
    running_max = equity_series.cummax()
    drawdown = (equity_series - running_max) / running_max * 100
    print(f"Max drawdown    : {drawdown.min():.2f}%")

    if n_buys > 0 and n_sells > 0:
        wins = 0
        pairs = min(n_buys, n_sells)
        buys = trades_df[trades_df["action"] == "BUY"].reset_index(drop=True)
        sells = trades_df[trades_df["action"] == "SELL"].reset_index(drop=True)
        for i in range(pairs):
            if sells.iloc[i]["price"] > buys.iloc[i]["price"]:
                wins += 1
        print(f"Win rate        : {wins}/{pairs} ({wins/pairs*100:.1f}%)")

    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backtest_results")
    os.makedirs(out_dir, exist_ok=True)
    equity_df.to_csv(os.path.join(out_dir, "equity_curve.csv"))
    trades_df.to_csv(os.path.join(out_dir, "trades.csv"), index=False)
    print(f"\nHasil disimpan ke: {out_dir}")


if __name__ == "__main__":
    main()