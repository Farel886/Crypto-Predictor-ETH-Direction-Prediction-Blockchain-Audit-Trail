import sys, os
from datetime import datetime, timezone
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import requests
import pandas as pd
from database.client import insert_ohlcv

# Urutan host: coba mirror resmi dulu, lalu fallback
HOSTS = [
    "https://data-api.binance.vision",
    "https://api.binance.us",
]

def fetch_klines(start_str, end_str, interval="1h"):
    start_ms = int(datetime.fromisoformat(start_str).replace(tzinfo=timezone.utc).timestamp() * 1000)
    end_ms = int(datetime.fromisoformat(end_str).replace(tzinfo=timezone.utc).timestamp() * 1000)
    
    for host in HOSTS:
        url = f"{host}/api/v3/klines"
        print(f"Mencoba host: {host}")
        all_data, current = [], start_ms
        try:
            while current < end_ms:
                r = requests.get(url, params={
                    "symbol": "ETHUSDT", "interval": interval,
                    "startTime": current, "limit": 1000
                }, timeout=30)
                r.raise_for_status()
                data = r.json()
                if not data: break
                all_data.extend(data)
                current = data[-1][0] + 1
                print(f"  Fetched {len(all_data)} baris...")
            if all_data:
                print(f"Berhasil via {host}")
                break
        except Exception as e:
            print(f"  Gagal di {host}: {type(e).__name__}: {e}")
            all_data = []  # reset dan coba host berikutnya
            continue
    
    if not all_data:
        raise RuntimeError("Semua host gagal.")
    
    df = pd.DataFrame(all_data, columns=["open_time","open","high","low","close","volume",
                                          "close_time","qav","num","tbbav","tbqav","ignore"])
    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    df = df.set_index("open_time")[["open","high","low","close","volume"]].astype(float)
    return df

if __name__ == "__main__":
    start, end = "2026-08-01", "2026-11-27"
    df = fetch_klines(start, end, "1h")
    print(f"Total: {len(df)} baris ({df.index.min()} s/d {df.index.max()})")
    
    rows = [{"timestamp": idx.isoformat(), "open": float(r.open), "high": float(r.high),
             "low": float(r.low), "close": float(r.close), "volume": float(r.volume)}
            for idx, r in df.iterrows()]
    for i in range(0, len(rows), 500):
        insert_ohlcv("ETH", rows[i:i+500])
        print(f"Inserted {i+len(rows[i:i+500])} baris")
    print("Selesai.")