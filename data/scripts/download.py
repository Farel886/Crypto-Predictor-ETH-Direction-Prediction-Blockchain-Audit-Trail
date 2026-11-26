"""
data/scripts/download.py
Baca data ETH OHLCV dari file Parquet lokal (Zenodo), simpan ke Supabase.
Tidak perlu request jaringan, menghindari masalah SSL/domain Binance.
"""
import sys
import os
from datetime import datetime

# Tambahkan root project ke sys.path agar bisa import database.client
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import pandas as pd
from database.client import insert_ohlcv


def load_eth_from_local(filepath: str = "ETH_OHLCV_1h.parquet") -> pd.DataFrame:
    """Baca file Parquet ETH, return DataFrame dengan format standar."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(
            f"File {filepath} tidak ditemukan. "
            f"Download ETH_OHLCV_Pack.zip dari Zenodo, ekstrak, "
            f"lalu taruh ETH_OHLCV_1h.parquet di root project."
        )

    df = pd.read_parquet(filepath)

    # Deteksi nama kolom waktu (Zenodo biasanya pakai 'open_time' atau index datetime)
    if "open_time" in df.columns:
        df["open_time"] = pd.to_datetime(df["open_time"])
        df = df.set_index("open_time")
    elif not isinstance(df.index, pd.DatetimeIndex):
        # Jika index bukan datetime, coba kolom pertama
        first_col = df.columns[0]
        df[first_col] = pd.to_datetime(df[first_col])
        df = df.set_index(first_col)

    # Pastikan kolom OHLCV ada dan bertipe float
    required = ["open", "high", "low", "close", "volume"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Kolom berikut tidak ada di file: {missing}. Kolom tersedia: {list(df.columns)}")

    df = df[required].astype(float)
    print(f"Berhasil load {len(df)} baris dari {filepath}")
    return df


def df_to_supabase_rows(df: pd.DataFrame) -> list[dict]:
    """Konversi DataFrame ke format yang diterima Supabase."""
    rows = []
    for idx, row in df.iterrows():
        rows.append({
            "timestamp": idx.isoformat(),
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": float(row["volume"]),
        })
    return rows


if __name__ == "__main__":
    # Path file Parquet (sesuaikan kalau kamu taruh di folder lain)
    parquet_path = "ETH_OHLCV_1h.parquet"

    df = load_eth_from_local(parquet_path)
    print(df.head())
    print(f"Total baris: {len(df)}")

    # Simpan ke Supabase per batch 500 baris
    rows = df_to_supabase_rows(df)
    batch_size = 500
    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        insert_ohlcv("ETH", batch)
        print(f"Inserted batch {i // batch_size + 1}: {len(batch)} baris")

    print("Selesai! Cek tabel ohlcv_data di Supabase.")