"""
database/client.py
Wrapper Supabase biar kode lain tinggal panggil fungsi simpel.
Mendukung dua sumber kredensial:
1. File .env lokal (untuk development)
2. Streamlit Secrets (untuk deploy di Streamlit Cloud)
"""
import os
from datetime import datetime
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Fallback ke Streamlit Secrets kalau .env tidak ada (misal di Streamlit Cloud)
if not SUPABASE_URL or not SUPABASE_KEY:
    try:
        import streamlit as st
        SUPABASE_URL = SUPABASE_URL or st.secrets.get("SUPABASE_URL")
        SUPABASE_KEY = SUPABASE_KEY or st.secrets.get("SUPABASE_KEY")
    except Exception:
        pass

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError(
        "SUPABASE_URL dan SUPABASE_KEY tidak ditemukan. "
        "Set di .env (lokal) atau di Streamlit Secrets (cloud)."
    )

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)


# ============================================
# SYMBOLS
# ============================================
def get_symbol_id(ticker: str) -> int:
    res = supabase.table("symbols").select("id").eq("ticker", ticker).execute()
    if not res.data:
        raise ValueError(f"Symbol {ticker} tidak ditemukan di tabel symbols")
    return res.data[0]["id"]


def get_all_symbols():
    res = supabase.table("symbols").select("*").execute()
    return res.data


# ============================================
# OHLCV DATA
# ============================================
def insert_ohlcv(ticker: str, rows: list[dict]):
    symbol_id = get_symbol_id(ticker)
    payload = [{**r, "symbol_id": symbol_id} for r in rows]
    res = supabase.table("ohlcv_data").upsert(
        payload, on_conflict="symbol_id,timestamp"
    ).execute()
    return res.data


def get_ohlcv(ticker: str, limit: int = 60000, latest: bool = False):
    """
    latest=False -> urut dari paling lama (training)
    latest=True  -> urut dari paling baru (prediksi), hasil dibalik jadi naik
    """
    symbol_id = get_symbol_id(ticker)
    all_rows = []
    page_size = 1000
    offset = 0

    while offset < limit:
        batch_size = min(page_size, limit - offset)
        res = (
            supabase.table("ohlcv_data")
            .select("*")
            .eq("symbol_id", symbol_id)
            .order("timestamp", desc=latest)
            .range(offset, offset + batch_size - 1)
            .execute()
        )
        if not res.data:
            break
        all_rows.extend(res.data)
        offset += len(res.data)
        print(f"  Fetched {len(all_rows)} / {limit} baris...")
        if len(res.data) < batch_size:
            break

    if latest:
        all_rows = list(reversed(all_rows))

    return all_rows


# ============================================
# MODEL PREDICTIONS
# ============================================
def insert_prediction(
    ticker: str,
    timestamp: str,
    predicted_direction: str,
    probability: float,
    model_version: str,
):
    symbol_id = get_symbol_id(ticker)
    payload = {
        "symbol_id": symbol_id,
        "timestamp": timestamp,
        "predicted_direction": predicted_direction,
        "probability": probability,
        "model_version": model_version,
    }
    res = supabase.table("model_predictions").insert(payload).execute()
    return res.data[0] if res.data else None


def get_predictions(ticker: str, limit: int = 100):
    symbol_id = get_symbol_id(ticker)
    res = (
        supabase.table("model_predictions")
        .select("*")
        .eq("symbol_id", symbol_id)
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return res.data


# ============================================
# TRADE SIGNALS
# ============================================
def insert_signal(
    prediction_id: int,
    ticker: str,
    signal: str,
    price: float,
    block_hash: str | None = None,
):
    symbol_id = get_symbol_id(ticker)
    payload = {
        "prediction_id": prediction_id,
        "symbol_id": symbol_id,
        "signal": signal,
        "price": price,
        "block_hash": block_hash,
    }
    res = supabase.table("trade_signals").insert(payload).execute()
    return res.data[0] if res.data else None


def get_signals(ticker: str, limit: int = 100):
    symbol_id = get_symbol_id(ticker)
    res = (
        supabase.table("trade_signals")
        .select("*")
        .eq("symbol_id", symbol_id)
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return res.data


# ============================================
# BLOCKCHAIN BLOCKS
# ============================================
def insert_block(index: int, timestamp: str, data: dict, hash_: str, previous_hash: str):
    payload = {
        "index": index,
        "timestamp": timestamp,
        "data": data,
        "hash": hash_,
        "previous_hash": previous_hash,
    }
    res = supabase.table("blockchain_blocks").insert(payload).execute()
    return res.data[0] if res.data else None


def get_latest_block():
    res = (
        supabase.table("blockchain_blocks")
        .select("*")
        .order("index", desc=True)
        .limit(1)
        .execute()
    )
    return res.data[0] if res.data else None


def get_all_blocks():
    res = (
        supabase.table("blockchain_blocks")
        .select("*")
        .order("index", desc=False)
        .execute()
    )
    return res.data


# ============================================
# TEST MANUAL
# ============================================
if __name__ == "__main__":
    print("Symbols:", get_all_symbols())
    print("ETH id:", get_symbol_id("ETH"))
    print("Latest block:", get_latest_block())