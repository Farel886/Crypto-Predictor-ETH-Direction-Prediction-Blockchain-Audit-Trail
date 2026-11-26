"""
data/scripts/update_data.py
Update data ETH dari data.binance.vision (arsip publik Binance, tanpa geo-restriction).
Ambil periode Agustus–November 2026, simpan ke Supabase.
"""
import sys
import os
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import pandas as pd
from binance_vision import fetch_data
from database.client import insert_ohlcv

TICKER = "ETHUSDT"
SYMBOL_DB = "ETH"


def download_from_vision(start: str, end: str, interval: str = "1h") -> pd.DataFrame:
    """Download dari data.binance.vision, return DataFrame."""
    print(f"Downloading {TICKER} {interval} dari {start} sampai {end}...")
    result = fetch_data(
        ticker=TICKER,
        start_date=start,
        end_date=end,
        market="spot",
        data_type="klines",
        interval=interval,
    )

    # FetchResult punya atribut: data, files_used, missing, failed
    rows_count = len(result.data) if result.data is not None else 0
    print(f"Rows: {rows_count} | Files: {result.files_used} | Missing: {result.missing} | Failed: {result.failed}")

    if result.data is None or result.data.empty:
        raise ValueError("Tidak ada data yang didownload.")

    df = result.data.copy()
    print(f"Kolom asli: {list(df.columns)}")
    return df


def normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    """Normalisasi kolom biar cocok dengan tabel ohlcv_data."""
    df = df.copy()

    # Deteksi kolom waktu (bisa 'open_time', 'timestamp', 'time', 'date')
    time_col = None
    for c in ["open_time", "timestamp", "time", "date"]:
        if c in df.columns:
            time_col = c
            break

    if time_col:
        df[time_col] = pd.to_datetime(df[time_col])
        df = df.set_index(time_col)
    elif not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index)

    # Pastikan kolom OHLCV ada
    required = ["open", "high", "low", "close", "volume"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Kolom tidak ada: {missing}. Kolom tersedia: {list(df.columns)}")

    df = df[required].astype(float)
    df = df.sort_index()
    return df


def df_to_rows(df: pd.DataFrame) -> list[dict]:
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
    # Update periode Agustus - November 2026
    start = "2026-08-01"
    end = "2026-11-26"

    df = download_from_vision(start, end, interval="1h")
    df = normalize_df(df)
    print(f"Data siap: {len(df)} baris ({df.index.min()} s/d {df.index.max()})")
    print(df.head())

    rows = df_to_rows(df)
    batch_size = 500
    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        insert_ohlcv(SYMBOL_DB, batch)
        print(f"Inserted batch {i // batch_size + 1}: {len(batch)} baris")

    print("Selesai! Cek tabel ohlcv_data di Supabase.")