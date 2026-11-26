"""
app/routes.py
Endpoint API untuk prediksi dan sinyal.
"""
from fastapi import APIRouter, HTTPException
from datetime import datetime
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.client import (
    get_predictions,
    get_signals,
    get_ohlcv,
    get_symbol_id,
)

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


@router.get("/symbols")
def list_symbols():
    """Daftar symbol yang tersedia (placeholder sederhana)."""
    return {"symbols": ["ETH", "BTC", "SOL"]}


@router.get("/predict/{ticker}")
def latest_prediction(ticker: str):
    """Prediksi terbaru untuk ticker tertentu."""
    try:
        preds = get_predictions(ticker.upper(), limit=1)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    if not preds:
        raise HTTPException(status_code=404, detail=f"Belum ada prediksi untuk {ticker}")

    p = preds[0]
    return {
        "ticker": ticker.upper(),
        "prediction_id": p["id"],
        "timestamp": p["timestamp"],
        "direction": p["predicted_direction"],
        "probability": float(p["probability"]),
        "model_version": p["model_version"],
        "created_at": p["created_at"],
    }


@router.get("/signals/{ticker}")
def latest_signals(ticker: str, limit: int = 10):
    """Riwayat sinyal terbaru untuk ticker tertentu."""
    try:
        signals = get_signals(ticker.upper(), limit=limit)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return {
        "ticker": ticker.upper(),
        "count": len(signals),
        "signals": [
            {
                "id": s["id"],
                "prediction_id": s["prediction_id"],
                "signal": s["signal"],
                "price": float(s["price"]),
                "block_hash": s["block_hash"],
                "created_at": s["created_at"],
            }
            for s in signals
        ],
    }


@router.get("/ohlcv/{ticker}")
def latest_ohlcv(ticker: str, limit: int = 10):
    """Data OHLCV terbaru."""
    try:
        rows = get_ohlcv(ticker.upper(), limit=limit, latest=True)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return {
        "ticker": ticker.upper(),
        "count": len(rows),
        "data": rows,
    }