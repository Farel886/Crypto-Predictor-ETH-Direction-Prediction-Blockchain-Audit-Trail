# Crypto Predictor
### ETH Direction Prediction & Blockchain Audit Trail

An educational machine learning project for analyzing Ethereum (ETH) market direction using historical OHLCV data, Random Forest classification, and a hash-based blockchain audit trail.

The project combines data processing, machine learning, database integration, backtesting, and REST API development into one system.

> **Disclaimer:** This project is intended for educational and experimental purposes only. Its predictive performance has not demonstrated a reliable trading advantage. It is not financial advice and should not be used to make real-money trading decisions.

---

## Overview

Crypto Predictor explores whether historical Ethereum market data can be used to classify short-term price direction.

The system processes historical OHLCV data, generates technical features, trains a Random Forest model, and records generated model outputs in a simple blockchain-inspired audit trail.

### Key Features

- **Machine Learning:** Random Forest classification for ETH price direction.
- **Market Data:** Historical ETH OHLCV data covering 2020–2026.
- **Feature Engineering:** Returns, moving averages, volatility, and volume-related features.
- **Signal Classification:** BUY, SELL, and WAIT labels based on prediction probabilities, for experimental analysis only.
- **Blockchain Audit Trail:** SHA-256 hashing to verify the integrity of recorded prediction entries.
- **Walk-Forward Backtesting:** Time-based evaluation designed to avoid training on future data.
- **REST API:** FastAPI endpoints for accessing predictions, signal records, and OHLCV data.
- **Database Integration:** Supabase PostgreSQL for structured data storage.

---

## Technology Stack

| Category | Technology |
|---|---|
| Programming Language | Python |
| Machine Learning | Scikit-learn |
| Model | Random Forest |
| Backend API | FastAPI |
| API Server | Uvicorn |
| Database | Supabase / PostgreSQL |
| Blockchain Integrity | SHA-256 |
| Data Format | Parquet |
| Data Source | Binance Data API |

---

## System Architecture

```text
Historical ETH OHLCV Data
          |
          v
   Data Processing
          |
          v
  Feature Engineering
          |
          v
   Random Forest
          |
          v
 Direction Prediction
       UP / DOWN
          |
          v
 Probability Classification
          |
          v
 Experimental Labels
  BUY / SELL / WAIT
          |
          v
  Blockchain Audit Trail
          |
          v
 Supabase PostgreSQL
          |
          v
      FastAPI
          |
          v
     REST API
```

## Project Structure

```text
Crypto-Predictor/
│
├── app/
│   ├── main.py
│   └── routes.py
│
├── blockchain/
│   ├── block.py
│   ├── chain.py
│   └── recorder.py
│
├── data/
│   ├── raw/
│   ├── proses/
│   └── scripts/
│       ├── download.py
│       └── update_vision_rest.py
│
├── database/
│   ├── schema.sql
│   └── client.py
│
├── ml/
│   ├── train.py
│   ├── predict.py
│   ├── generate_signal.py
│   ├── backtest.py
│   └── models/
│
├── notenooks/
│
├── tests/
│
├── requirements.txt
├── .gitignore
└── README.md
```

## Database Design

The project uses Supabase PostgreSQL to store market data, predictions, experimental classifications, and blockchain records.

| Table | Primary Key | Purpose |
|---|---|---|
| `symbols` | `id` | Asset information |
| `ohlcv_data` | `id` | Historical market data |
| `model_predictions` | `id` | Machine learning predictions |
| `trade_signals` | `id` | Experimental classification records |
| `blockchain_blocks` | `index` | Blockchain audit records |

### Database Relationships

- `ohlcv_data.symbol_id` → `symbols.id`
- `model_predictions.symbol_id` → `symbols.id`
- `trade_signals.prediction_id` → `model_predictions.id`
- `trade_signals.symbol_id` → `symbols.id`

---

## Installation

### Requirements

- Python 3.10 or newer
- Git
- Supabase account
- Internet connection

### 1. Clone Repository

```bash
git clone https://github.com/Farel886/Crypto-Predictor-ETH-Direction-Prediction-Blockchain-Audit-Trail.git

cd Crypto-Predictor-ETH-Direction-Prediction-Blockchain-Audit-Trail
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Environment Configuration

Create a `.env` file in the project root directory.

```env
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_KEY=<your-supabase-key>
```

Replace the placeholders with your own Supabase project credentials.

**Security Notes:**
- Never commit `.env` to GitHub.
- Never expose secret keys or private credentials.
- Use appropriate Supabase Row Level Security policies.
- Do not use administrative service-role keys in public-facing applications.

### 4. Database Setup

1. Open your Supabase project.
2. Navigate to SQL Editor.
3. Execute the SQL script from `database/schema.sql`.
4. Verify that the required tables have been created.

### 5. Import Historical Data

Place the ETH OHLCV Parquet dataset in the project root directory.

Run:

```bash
python data/scripts/download.py
```

To update market data:

```bash
python data/scripts/update_vision_rest.py
```

---

## Running the Project

### Model Training

```bash
python ml/train.py
```

Trains the Random Forest classifier using a chronological training/testing split.

### Generate Predictions

```bash
python ml/predict.py
```

Processes recent historical data and generates direction predictions.

### Generate Experimental Classifications

```bash
python ml/generate_signal.py
```

Converts prediction probabilities into experimental BUY, SELL, or WAIT labels.

### Blockchain Audit Trail

```bash
python blockchain/recorder.py
```

Records eligible prediction entries and verifies blockchain hash integrity.

### Walk-Forward Backtesting

```bash
python ml/backtest.py
```

Evaluates model behavior on chronological test data.

### Start REST API

```bash
uvicorn app.main:app --reload
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

---

## REST API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API information |
| GET | `/health` | Health check |
| GET | `/predict/{ticker}` | Latest prediction |
| GET | `/signals/{ticker}?limit=N` | Classification history |
| GET | `/ohlcv/{ticker}?limit=N` | Latest OHLCV records |

Example request:

```bash
curl http://127.0.0.1:8000/predict/ETH
```

---

## Backtesting Results

The project includes two evaluation approaches to demonstrate the importance of proper time-based validation.

### In-Sample Evaluation

<sub>Not a valid measure of future predictive performance due to data leakage.</sub>

| Metric | Result |
|---|---:|
| Strategy Return | +36.223% |
| Buy & Hold Return | +1.368% |
| Win Rate | 70.3% |
| Number of Trades | 903 |

### Walk-Forward Evaluation

<sub>Chronological out-of-sample evaluation.</sub>

| Metric | Result |
|---|---:|
| Test Period | 2025-04-06 – 2026-07-30 |
| Strategy Return | -36.86% |
| Buy & Hold Return | +21.84% |
| Difference | -58.69% |
| Win Rate | 53.3% |
| Number of Trades | 121 |
| Maximum Drawdown | -67.98% |

### Analysis

The walk-forward evaluation shows that the model did not outperform the buy-and-hold benchmark during the tested period.

With approximately 52% classification accuracy, the model demonstrated limited predictive ability.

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
