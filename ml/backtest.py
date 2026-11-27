"""
ml/backtest.py
Backtest walk-forward long-short yang benar secara akuntansi.

Aturan:
- BUY  → tutup short (kalau ada), buka long
- SELL → tutup long (kalau ada), buka short
- WAIT → tidak ada aksi
- Eksekusi di bar berikutnya (close bar i+1)
- Stop-loss: kalau equity turun di bawah (1 - STOP_LOSS) * modal awal, paksa tutup posisi

Equity = capital + position * price
  position > 0 → long (pegang aset)
  position < 0 → short (utang aset, proceeds sudah masuk capital)

Usage: python ml/backtest.py ETH
       python ml/backtest.py BTC 0.55 0.45
"""
import sys
import os
import joblib
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.client import get_ohlcv

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
DEFAULT_TICKER = "ETH"

INITIAL_CAPITAL = 1000.0
FEE_RATE = 0.001
DEFAULT_BUY_THRESHOLD = 0.55
DEFAULT_SELL_THRESHOLD = 0.45
STOP_LOSS_PCT = 0.35   # paksa tutup kalau equity < 80% modal awal


def load_model(ticker: str):
    path = os.path.join(MODEL_DIR, f"xgb_{ticker.lower()}_1h.pkl")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Model tidak ditemukan di {path}. Jalankan ml/train.py {ticker} dulu.")
    return joblib.load(path)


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


def prob_to_signal(p_up: float, buy_th: float, sell_th: float) -> str:
    if p_up >= buy_th:
        return "BUY"
    elif p_up <= sell_th:
        return "SELL"
    return "WAIT"


def close_position(capital: float, position: float, price: float) -> tuple[float, float, str | None]:
    """
    Tutup posisi (long atau short) di harga `price`.
    Return (capital_baru, position_baru=0, action_label)
    """
    if position > 0:
        # Jual long
        capital += position * price * (1 - FEE_RATE)
        return capital, 0.0, "SELL"
    elif position < 0:
        # Cover short: beli kembali aset yang dipinjam
        cover_cost = abs(position) * price * (1 + FEE_RATE)
        capital -= cover_cost
        return capital, 0.0, "COVER"
    return capital, position, None


def run_backtest_long_short(df, model, feature_cols, buy_th, sell_th):
    print("Prediksi batch...")
    X_all = df[feature_cols].values
    p_up_all = model.predict_proba(X_all)[:, 1]
    print(f"Selesai prediksi {len(p_up_all)} baris.")

    capital = INITIAL_CAPITAL
    position = 0.0
    trades = []
    equity_curve = []
    stop_loss_triggered = False

    for i in range(len(df) - 1):
        p_up = float(p_up_all[i])
        signal = prob_to_signal(p_up, buy_th, sell_th)
        exec_price = float(df["close"].iloc[i + 1])
        ts_exec = df.index[i + 1]

        # Cek stop-loss dulu (berdasarkan equity saat ini di exec_price)
        equity_now = capital + position * exec_price
        if not stop_loss_triggered and position != 0 and equity_now < INITIAL_CAPITAL * (1 - STOP_LOSS_PCT):
            capital, position, action = close_position(capital, position, exec_price)
            if action:
                trades.append({"timestamp": ts_exec, "action": action + "_SL", "price": exec_price, "p_up": p_up})
            stop_loss_triggered = True  # berhenti trading setelah kena SL

        if not stop_loss_triggered:
            if signal == "BUY":
                # Tutup short dulu kalau ada
                if position < 0:
                    capital, position, action = close_position(capital, position, exec_price)
                    if action:
                        trades.append({"timestamp": ts_exec, "action": action, "price": exec_price, "p_up": p_up})
                # Buka long
                if position == 0 and capital > 0:
                    position = (capital * (1 - FEE_RATE)) / exec_price
                    capital = 0.0
                    trades.append({"timestamp": ts_exec, "action": "BUY", "price": exec_price, "p_up": p_up})

            elif signal == "SELL":
                # Tutup long dulu kalau ada
                if position > 0:
                    capital, position, action = close_position(capital, position, exec_price)
                    if action:
                        trades.append({"timestamp": ts_exec, "action": action, "price": exec_price, "p_up": p_up})
                # Buka short: jual aset pinjaman, proceeds masuk capital
                if position == 0 and capital > 0:
                    short_size = (capital * (1 - FEE_RATE)) / exec_price
                    position = -short_size
                    capital += short_size * exec_price * (1 - FEE_RATE)
                    trades.append({"timestamp": ts_exec, "action": "SHORT", "price": exec_price, "p_up": p_up})

        equity = capital + position * exec_price
        equity_curve.append({"timestamp": ts_exec, "equity": equity})

    # Tutup posisi terakhir di akhir periode
    if position != 0:
        last_price = float(df["close"].iloc[-1])
        last_ts = df.index[-1]
        capital, position, action = close_position(capital, position, last_price)
        if action:
            trades.append({"timestamp": last_ts, "action": action + "_END", "price": last_price, "p_up": None})
        equity_curve.append({"timestamp": last_ts, "equity": capital})

    return pd.DataFrame(equity_curve).set_index("timestamp"), pd.DataFrame(trades)


def main():
    ticker = sys.argv[1].upper() if len(sys.argv) > 1 else DEFAULT_TICKER
    buy_th = float(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_BUY_THRESHOLD
    sell_th = float(sys.argv[3]) if len(sys.argv) > 3 else DEFAULT_SELL_THRESHOLD

    if buy_th <= sell_th:
        raise ValueError(f"BUY threshold ({buy_th}) harus > SELL threshold ({sell_th}).")

    bundle = load_model(ticker)
    model = bundle["model"]
    feature_cols = bundle["feature_cols"]
    test_start = pd.to_datetime(bundle["test_start"])
    test_end = pd.to_datetime(bundle["test_end"])
    print(f"Ticker: {ticker} | Threshold BUY {buy_th} / SELL {sell_th}")
    print(f"Periode test: {test_start} s/d {test_end}")

    rows = get_ohlcv(ticker, limit=60000, latest=False)
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").set_index("timestamp")
    df = df[["open", "high", "low", "close", "volume"]].astype(float)

    df = add_features(df)
    df = df.dropna(subset=feature_cols)
    df_test = df[(df.index >= test_start) & (df.index <= test_end)].copy()
    print(f"Data backtest: {len(df_test)} baris")

    if len(df_test) < 10:
        raise ValueError("Data test terlalu sedikit.")

    equity_df, trades_df = run_backtest_long_short(df_test, model, feature_cols, buy_th, sell_th)

    final_equity = float(equity_df["equity"].iloc[-1])
    strategy_return = (final_equity - INITIAL_CAPITAL) / INITIAL_CAPITAL * 100

    first_price = float(df_test["close"].iloc[0])
    last_price = float(df_test["close"].iloc[-1])
    bh_return = (last_price / first_price - 1) * 100

    n_trades = len(trades_df)
    action_counts = trades_df["action"].value_counts().to_dict() if n_trades else {}

    print(f"\n=== HASIL BACKTEST {ticker} (LONG-SHORT, WALK-FORWARD) ===")
    print(f"Periode         : {df_test.index.min().date()} s/d {df_test.index.max().date()}")
    print(f"Threshold       : BUY >= {buy_th} | SELL <= {sell_th}")
    print(f"Stop-loss       : {STOP_LOSS_PCT*100:.0f}% dari modal awal")
    print(f"Modal awal      : {INITIAL_CAPITAL:.2f} USDT")
    print(f"Modal akhir     : {final_equity:.2f} USDT")
    print(f"Return strategi : {strategy_return:+.2f}%")
    print(f"Return buy&hold : {bh_return:+.2f}%")
    print(f"Selisih         : {strategy_return - bh_return:+.2f}%")
    print(f"Jumlah trade    : {n_trades} {action_counts}")

    equity_series = equity_df["equity"]
    running_max = equity_series.cummax()
    drawdown = (equity_series - running_max) / running_max * 100
    print(f"Max drawdown    : {drawdown.min():.2f}%")

    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backtest_results")
    os.makedirs(out_dir, exist_ok=True)
    equity_df.to_csv(os.path.join(out_dir, f"equity_{ticker.lower()}.csv"))
    trades_df.to_csv(os.path.join(out_dir, f"trades_{ticker.lower()}.csv"), index=False)
    print(f"\nHasil disimpan ke: {out_dir}")


if __name__ == "__main__":
    main()