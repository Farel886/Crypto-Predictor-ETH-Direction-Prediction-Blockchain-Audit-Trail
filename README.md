# Crypto Predictor — ETH/BTC/SOL Direction Prediction with Blockchain Audit Trail

A machine learning pipeline for predicting short-term cryptocurrency price direction (up/down), generating BUY/SELL/WAIT trading signals, and recording every signal in a lightweight blockchain-based audit trail.

> **Disclaimer:** This project is intended for educational and experimental purposes only. The predictive model has not demonstrated a reliable trading edge (see [Backtest Results](#backtest-results)). **Do not use it for live trading with real funds.**

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Database Schema](#database-schema)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [API Reference](#api-reference)
- [Backtest Results](#backtest-results)
- [Limitations](#limitations)
- [Roadmap](#roadmap)
- [License](#license)

---

## Overview

This project implements an end-to-end pipeline for cryptocurrency direction prediction:

1. **Data ingestion** — historical OHLCV data (1-hour candles) for ETH, BTC, and SOL, stored in Supabase (PostgreSQL).
2. **Feature engineering** — returns, moving averages, volatility, volume ratios, RSI (14), and MACD.
3. **Model training** — per-symbol XGBoost classifiers with a time-based 80/20 train/test split.
4. **Signal generation** — probability thresholds mapped to BUY / SELL / WAIT signals.
5. **Audit trail** — every signal is recorded in a SHA-256 hash chain (blockchain) for immutability.
6. **Backtesting** — walk-forward long-short simulation with transaction fees and stop-loss.
7. **Interfaces** — FastAPI REST endpoints, a Streamlit dashboard, and a Next.js frontend.

---

## Features

| Category | Details |
|---|---|
| **Data** | ETH (2020–2026, 60,000+ rows), BTC and SOL (2024–2026, 25,000+ rows), 1-hour OHLCV |
| **Model** | XGBoost per symbol; features include RSI-14 and MACD |
| **Signals** | BUY / SELL / WAIT based on configurable probability thresholds |
| **Audit** | SHA-256 hash chain with tamper detection |
| **Backtest** | Walk-forward, long-short, 0.1% fee, configurable stop-loss |
| **API** | FastAPI with automatic Swagger documentation |
| **Dashboard** | Streamlit — candlestick, per-candle volume, Isolation Forest outlier detection |
| **Frontend** | Next.js — queries Supabase directly |
| **Tests** | 10 unit tests (6 blockchain, 4 signal logic) |

---

## Architecture
Data Source (Supabase / PostgreSQL)
│
▼
Feature Engineering (returns, MA, volatility, volume, RSI, MACD)
│
▼
XGBoost Classifier → Direction (up / down)
│
▼
Threshold Mapping → Signal (BUY / SELL / WAIT)
│
▼
Blockchain Audit Trail + trade_signals table
│
▼
FastAPI · Streamlit Dashboard · Next.js Frontend

text

---

## Database Schema

| Table | Primary Key | Foreign Key(s) |
|---|---|---|
| `symbols` | `id` | — |
| `ohlcv_data` | `id` | `symbol_id → symbols.id` |
| `model_predictions` | `id` | `symbol_id → symbols.id` |
| `trade_signals` | `id` | `prediction_id → model_predictions.id`, `symbol_id → symbols.id` |
| `blockchain_blocks` | `index` | — |

The DDL is defined in `database/schema.sql`.

---

## Project Structure
crypto-predictor/
├── .env # Supabase credentials (not committed)
├── requirements.txt
├── ETH_OHLCV_1h.parquet # Initial ETH dataset (from Zenodo)
├── data/
│ ├── raw/
│ ├── proses/
│ └── scripts/
│ ├── download.py # Import Parquet into Supabase
│ └── update_vision_rest.py # Update data via data-api.binance.vision
├── database/
│ ├── schema.sql # DDL and seed data
│ └── client.py # supabase-py wrapper
├── ml/
│ ├── train.py # Train XGBoost (RSI/MACD features)
│ ├── predict.py # Predict latest data
│ ├── generate_signal.py # Map probability to signal
│ ├── backtest.py # Walk-forward long-short backtest
│ └── models/ # xgb_{eth,btc,sol}_1h.pkl
├── blockchain/
│ ├── block.py # Block class (SHA-256)
│ ├── chain.py # SimpleBlockchain class
│ └── recorder.py # Record signals to blockchain
├── app/
│ ├── main.py # FastAPI entry point
│ ├── routes.py # API endpoints
│ └── dashboard.py # Streamlit dashboard
├── frontend/ # Next.js (queries Supabase directly)
│ ├── app/page.js
│ └── lib/supabase.js
└── tests/
├── test_blockchain.py # 6 tests
└── test_signal.py # 4 tests

text

---

## Prerequisites

- Python 3.10 or later
- Node.js 20.9 or later (for the Next.js frontend)
- A free [Supabase](https://supabase.com) account

---

## Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd crypto-predictor
2. Install Python dependencies
bash
pip install -r requirements.txt
Minimum requirements.txt:

text
supabase>=2.0.0
python-dotenv>=1.0.0
pandas>=2.0.0
pyarrow>=14.0.0
scikit-learn>=1.3.0
xgboost>=2.0.0
joblib>=1.3.0
requests>=2.31.0
fastapi>=0.110.0
uvicorn>=0.29.0
streamlit>=1.35.0
plotly>=5.20.0
pytest>=8.0.0
3. Install frontend dependencies
bash
cd frontend
npm install
cd ..
Configuration
Backend — .env (project root)
env
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_KEY=<anon-public-key>
Obtain these values from Supabase → Project Settings → API.

Frontend — frontend/.env.local
env
NEXT_PUBLIC_SUPABASE_URL=https://<project-ref>.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=<anon-public-key>
Use the anon/public key only. Never expose the service_role key in a client application.

Database setup
Open Supabase → SQL Editor.

Execute the contents of database/schema.sql.

If row-level security blocks inserts or reads during development, disable it:

sql
ALTER TABLE symbols DISABLE ROW LEVEL SECURITY;
ALTER TABLE ohlcv_data DISABLE ROW LEVEL SECURITY;
ALTER TABLE model_predictions DISABLE ROW LEVEL SECURITY;
ALTER TABLE trade_signals DISABLE ROW LEVEL SECURITY;
ALTER TABLE blockchain_blocks DISABLE ROW LEVEL SECURITY;
Data ingestion
ETH (Zenodo dataset):

Download ETH_OHLCV_Pack.zip from Zenodo.

Extract ETH_OHLCV_1h.parquet into the project root.

Run:

bash
python data/scripts/download.py
BTC and SOL (Binance Vision mirror):

bash
python data/scripts/update_vision_rest.py
This script uses data-api.binance.vision, which is not subject to the geo-restrictions that affect api.binance.com in some networks.

Usage
Train models
bash
python ml/train.py ETH
python ml/train.py BTC
python ml/train.py SOL
Outputs accuracy, classification report, and feature importance. Models are saved to ml/models/xgb_<ticker>_1h.pkl.

Generate predictions
bash
python ml/predict.py ETH
python ml/predict.py BTC
python ml/predict.py SOL
Fetches the latest 200 bars, computes features, predicts direction, and stores the result in model_predictions.

Generate trading signals
bash
python ml/generate_signal.py ETH
python ml/generate_signal.py BTC
python ml/generate_signal.py SOL
Default thresholds: P(up) ≥ 0.55 → BUY, P(up) ≤ 0.45 → SELL, otherwise WAIT.

Record signals to the blockchain
bash
python blockchain/recorder.py
Records any signal without a block_hash and verifies chain integrity.

Run the backtest
bash
python ml/backtest.py ETH
python ml/backtest.py BTC 0.52 0.48
python ml/backtest.py SOL 0.52 0.48
Optional arguments: BUY threshold, SELL threshold.

Start the API
bash
uvicorn app.main:app --reload
Swagger UI: http://127.0.0.1:8000/docs

Start the Streamlit dashboard
bash
streamlit run app/dashboard.py
Dashboard: http://localhost:8501

Start the Next.js frontend
bash
cd frontend
npm run dev
Frontend: http://localhost:3000

Run the tests
bash
pytest tests/ -v
Expected: 10 passed.

API Reference
Method	Endpoint	Description
GET	/	API information
GET	/health	Health check
GET	/predict/{ticker}	Latest prediction
GET	/signals/{ticker}?limit=N	Recent signals
GET	/ohlcv/{ticker}?limit=N	Recent OHLCV data
Example:

bash
curl http://127.0.0.1:8000/predict/ETH
Backtest Results
Training — Test Accuracy
Symbol	Test Period	Accuracy
ETH	2025-06-24 – 2026-11-06	52.42%
BTC	2025-06-24 – 2026-11-06	51.46%
SOL	2026-04-29 – 2026-11-27	50.50%
Top features across all symbols: close_ma6_ratio, close_open_range, return_3. RSI and MACD rank within the top 10 but are not dominant.

Walk-Forward Long-Short Backtest
Threshold 0.52 / 0.48, stop-loss 20%, fee 0.1% per trade.

Symbol	Strategy Return	Buy & Hold	Difference	Trades	Max Drawdown
ETH	−20.47%	−7.36%	−13.11%	556	−27.08%
BTC	−20.60%	−28.34%	+7.74%	232	−20.98%
SOL	−20.30%	−13.57%	−6.74%	236	−20.90%
Interpretation:

Only BTC outperformed buy-and-hold (+7.74 percentage points). This reflects a poor buy-and-hold baseline during the test period, not a strong strategy.

All strategies remain net negative (−20% to −21%), consistent with test accuracy of ~51–52%.

The 20% stop-loss was triggered once per symbol, after which trading halted for the remainder of the period. This may be too tight.

Comparison with the Previous Random Forest Model
Metric	Random Forest (long-only)	XGBoost (long-short)
ETH accuracy	52.34%	52.42%
ETH return	−36.86%	−20.47%
BTC return	—	−20.60% (vs BH −28.34%)
XGBoost with long-short improves upon the earlier long-only Random Forest baseline, but does not yet produce a profitable strategy.

Limitations
Test accuracy is approximately 51–52%, close to random for 1-hour direction prediction.

The model is reactive rather than predictive — downward predictions tend to appear after a downtrend has already begun.

The blockchain component is not production-grade — it provides a hash-chained audit log only; it does not implement consensus, decentralization, or proof-of-work.

Row-level security is disabled for development. Do not deploy without proper policies.

Binance data is sourced via data-api.binance.vision because api.binance.com is blocked on some networks.

The Next.js frontend queries Supabase directly (not via FastAPI) to avoid ECONNREFUSED errors in Server Components.

<<<<<<< HEAD
This result highlights an important machine learning principle:

**A model that performs well during training does not necessarily generalize to unseen data.**

---

## Limitations

- The model has limited predictive performance.
- Historical patterns may not represent future market behavior.
- The model may react to existing trends rather than anticipate them.
- Backtesting results depend on the dataset, assumptions, and evaluation period.
- The blockchain implementation is a simplified hash-linked data structure, not a decentralized production blockchain.
- Database security policies require proper configuration before deployment.
- The project does not establish a reliable financial trading strategy.

---

## Future Development

- [ ] Add additional technical indicators such as RSI and MACD.
- [ ] Experiment with alternative machine learning models.
- [ ] Improve feature engineering.
- [ ] Expand model evaluation across different time periods.
- [ ] Improve blockchain integrity verification.
- [ ] Expand automated testing.
- [ ] Develop a dedicated frontend dashboard.
- [ ] Improve API documentation and error handling.

---

## License

MIT License.

This project is provided for educational and research purposes.

---

**Developed by [Farel886](https://github.com/Farel886)**

*Exploring Machine Learning, Data Engineering, and Blockchain Technology.*
=======
Roadmap
□ Add further technical indicators (Bollinger Bands, ATR, Stochastic Oscillator)
□ Evaluate alternative models (LightGBM, LSTM, Transformer)
□ Extend prediction horizons (4h, 1d)
□ Implement trailing stop-loss and position sizing
□ Add periodic retraining in the walk-forward loop
□ Deploy: Next.js to Vercel, Streamlit to Streamlit Cloud, FastAPI to Railway
□ Add candlestick chart to the Next.js frontend (lightweight-charts or recharts)
□ Select long-only vs long-short per symbol based on backtest results
>>>>>>> bcd64a4 (Add frontend, dashboard, XGBoost models, update README)
