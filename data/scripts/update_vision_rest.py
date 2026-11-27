"""
data/scripts/update_vision_rest.py
Ambil data OHLCV dari data-api.binance.vision (mirror publik, tanpa geo-restriction).
Dioptimasi: batch insert 2000, rentang 2024-2026, progress print ringkas.
"""
import sys
import os
from datetime import datetime, timezone

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import requests
import pandas as pd
from database.client import insert_ohlcv

# Mapping ticker DB -> pair Binance
SYMBOL_MAP = {
    "ETH": "ETHUSDT",
    "BTC": "BTCUSDT",
    "SOL": "SOLUSDT",
}

HOSTS = [
    "https://data-api.binance.vision",
    "https://api.binance.us",
]

BATCH_SIZE = 2000


def fetch_klines(pair: str, start_str: str, end_str: str, interval: str = "1h") -> pd.DataFrame:
    """Download klines dari mirror Binance, fallback antar host."""
    start_ms = int(datetime.fromisoformat(start_str).replace(tzinfo=timezone.utc).timestamp() * 1000)
    end_ms = int(datetime.fromisoformat(end_str).replace(tzinfo=timezone.utc).timestamp() * 1000)

    for host in HOSTS:
        url = f"{host}/api/v3/klines"
        print(f"  Host: {host}")
        all_data, current = [], start_ms
        try:
            while current < end_ms:
                r = requests.get(
                    url,
                    params={
                        "symbol": pair,
                        "interval": interval,
                        "startTime": current,
                        "limit": 1000,
                    },
                    timeout=30,
                )
                r.raise_for_status()
                data = r.json()
                if not data:
                    break
                all_data.extend(data)
                current = data[-1][0] + 1
                print(f"    {len(all_data)} baris...", end="\r")
            print()  # newline setelah progress
            if all_data:
                print(f"  OK via {host}")
                return _to_dataframe(all_data)
        except Exception as e:
            print(f"\n  Gagal di {host}: {type(e).__name__}: {e}")
            all_data = []
            continue

    raise RuntimeError(f"Semua host gagal untuk {pair}.")


def _to_dataframe(all_data: list) -> pd.DataFrame:
    df = pd.DataFrame(
        all_data,
        columns=[
            "open_time", "open", "high", "low", "close", "volume",
            "close_time", "qav", "num", "tbbav", "tbqav", "ignore",
        ],
    )
    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    df = df.set_index("open_time")[["open", "high", "low", "close", "volume"]].astype(float)
    return df


def update_symbol(db_ticker: str, start: str, end: str, interval: str = "1h") -> None:
    pair = SYMBOL_MAP.get(db_ticker)
    if not pair:
        raise ValueError(f"Ticker {db_ticker} tidak dikenal. Pilihan: {list(SYMBOL_MAP)}")

    print(f"\n=== {db_ticker} ({pair}) ===")
    df = fetch_klines(pair, start, end, interval)
    print(f"Total: {len(df)} baris ({df.index.min()} s/d {df.index.max()})")

    rows = [
        {
            "timestamp": idx.isoformat(),
            "open": float(r.open),
            "high": float(r.high),
            "low": float(r.low),
            "close": float(r.close),
            "volume": float(r.volume),
        }
        for idx, r in df.iterrows()
    ]

    total = len(rows)
    for i in range(0, total, BATCH_SIZE):
        batch = rows[i : i + BATCH_SIZE]
        insert_ohlcv(db_ticker, batch)
        done = min(i + BATCH_SIZE, total)
        print(f"  Inserted {done} / {total} baris")

    print(f"Selesai {db_ticker}.")


if __name__ == "__main__":
    start = "2024-01-01"
    end = "2026-11-27"
    interval = "1h"

    for ticker in ["ETH", "BTC", "SOL"]:
        try:
            update_symbol(ticker, start, end, interval)
        except Exception as e:
            print(f"Gagal update {ticker}: {e}")