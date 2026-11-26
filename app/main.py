"""
app/main.py
Entry point FastAPI.
Jalankan: uvicorn app.main:app --reload
"""
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes import router

app = FastAPI(
    title="Crypto Predictor API",
    description="API prediksi arah ETH dan sinyal trading",
    version="1.0.0",
)

# CORS biar bisa diakses dari frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
def root():
    return {
        "message": "Crypto Predictor API",
        "docs": "/docs",
        "health": "/health",
    }