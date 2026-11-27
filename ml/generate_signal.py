"""
ml/generate_signal.py
Ambil prediksi terbaru, ubah jadi sinyal BUY/SELL/WAIT, simpan ke Supabase.
Usage: python ml/generate_signal.py ETH
       python ml/generate_signal.py BTC
"""
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.client import get_predictions, insert_signal, get_ohlcv

DEFAULT_TICKER = "ETH"
BUY_THRESHOLD = 0.60
SELL_THRESHOLD = 0.40


def prob_to_signal(p_up: float) -> str:
    if p_up >= BUY_THRESHOLD:
        return "BUY"
    elif p_up <= SELL_THRESHOLD:
        return "SELL"
    return "WAIT"


def main():
    ticker = sys.argv[1].upper() if len(sys.argv) > 1 else DEFAULT_TICKER

    preds = get_predictions(ticker, limit=1)
    if not preds:
        raise ValueError(f"Belum ada prediksi {ticker}. Jalankan ml/predict.py {ticker} dulu.")
    pred = preds[0]

    direction = pred["predicted_direction"]
    prob = float(pred["probability"])
    p_up = prob if direction == "up" else (1.0 - prob)

    signal = prob_to_signal(p_up)

    rows = get_ohlcv(ticker, limit=1, latest=True)
    latest_price = float(rows[-1]["close"]) if rows else 0.0

    print(f"\n=== SINYAL {ticker} ===")
    print(f"Prediction ID  : {pred['id']}")
    print(f"Timestamp pred : {pred['timestamp']}")
    print(f"Arah model     : {direction.upper()}")
    print(f"P(up)          : {p_up:.4f}")
    print(f"Harga terbaru  : {latest_price:.2f}")
    print(f">>> SINYAL     : {signal} <<<")

    saved = insert_signal(
        prediction_id=pred["id"],
        ticker=ticker,
        signal=signal,
        price=latest_price,
        block_hash=None,
    )
    if saved:
        print(f"Sinyal disimpan (id={saved['id']})")
    else:
        print("Gagal menyimpan sinyal.")


if __name__ == "__main__":
    main()