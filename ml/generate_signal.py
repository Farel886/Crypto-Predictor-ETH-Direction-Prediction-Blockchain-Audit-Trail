"""
ml/generate_signal.py
Ambil prediksi terbaru dari Supabase, ubah jadi sinyal BUY/SELL/WAIT
pakai ambang batas, simpan ke tabel trade_signals.
"""
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.client import get_predictions, insert_signal, get_ohlcv

TICKER = "ETH"

# Ambang batas (bisa di-tuning)
BUY_THRESHOLD = 0.60    # P(up) > 0.60 → BUY
SELL_THRESHOLD = 0.40   # P(up) < 0.40 → SELL
# Di antara 0.40 dan 0.60 → WAIT


def prob_to_signal(p_up: float) -> str:
    """Ubah probabilitas naik jadi sinyal."""
    if p_up >= BUY_THRESHOLD:
        return "BUY"
    elif p_up <= SELL_THRESHOLD:
        return "SELL"
    else:
        return "WAIT"


def main():
    # 1. Ambil prediksi terbaru
    preds = get_predictions(TICKER, limit=1)
    if not preds:
        raise ValueError("Belum ada prediksi. Jalankan ml/predict.py dulu.")
    pred = preds[0]

    # 2. Hitung p_up dari data prediksi
    direction = pred["predicted_direction"]
    prob = float(pred["probability"])
    # probability = max(p_up, p_down), jadi kalau direction=up → p_up=prob
    p_up = prob if direction == "up" else (1.0 - prob)

    # 3. Tentukan sinyal
    signal = prob_to_signal(p_up)

    # 4. Ambil harga terbaru buat dicatat
    rows = get_ohlcv(TICKER, limit=1, latest=True)
    latest_price = float(rows[-1]["close"]) if rows else 0.0

    print(f"\n=== SINYAL {TICKER} ===")
    print(f"Prediction ID  : {pred['id']}")
    print(f"Timestamp pred : {pred['timestamp']}")
    print(f"Arah model     : {direction.upper()}")
    print(f"P(up)          : {p_up:.4f}")
    print(f"P(down)        : {1 - p_up:.4f}")
    print(f"Threshold BUY  : >= {BUY_THRESHOLD}")
    print(f"Threshold SELL : <= {SELL_THRESHOLD}")
    print(f"Harga terbaru  : {latest_price:.2f}")
    print(f">>> SINYAL     : {signal} <<<")

    # 5. Simpan ke Supabase
    saved = insert_signal(
        prediction_id=pred["id"],
        ticker=TICKER,
        signal=signal,
        price=latest_price,
        block_hash=None,  # nanti diisi oleh blockchain/recorder.py
    )
    if saved:
        print(f"Sinyal disimpan ke Supabase (id={saved['id']})")
    else:
        print("Gagal menyimpan sinyal.")


if __name__ == "__main__":
    main()