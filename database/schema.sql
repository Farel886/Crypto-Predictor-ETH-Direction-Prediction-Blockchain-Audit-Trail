-- ============================================
-- SCHEMA: Crypto Predictor
-- Jalankan sekali di Supabase SQL Editor
-- ============================================

-- 1. Tabel symbols (induk, harus dibuat pertama)
CREATE TABLE symbols (
    id SERIAL PRIMARY KEY,
    ticker VARCHAR(10) UNIQUE NOT NULL,
    name VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. Tabel ohlcv_data (data harga)
CREATE TABLE ohlcv_data (
    id SERIAL PRIMARY KEY,
    symbol_id INTEGER NOT NULL REFERENCES symbols(id) ON DELETE CASCADE,
    timestamp TIMESTAMPTZ NOT NULL,
    open NUMERIC(18,8) NOT NULL,
    high NUMERIC(18,8) NOT NULL,
    low NUMERIC(18,8) NOT NULL,
    close NUMERIC(18,8) NOT NULL,
    volume NUMERIC(24,8) NOT NULL,
    UNIQUE(symbol_id, timestamp)
);

-- 3. Tabel model_predictions (hasil prediksi model)
CREATE TABLE model_predictions (
    id SERIAL PRIMARY KEY,
    symbol_id INTEGER NOT NULL REFERENCES symbols(id) ON DELETE CASCADE,
    timestamp TIMESTAMPTZ NOT NULL,
    predicted_direction VARCHAR(4) NOT NULL CHECK (predicted_direction IN ('up', 'down')),
    probability NUMERIC(5,4) NOT NULL CHECK (probability >= 0 AND probability <= 1),
    model_version VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 4. Tabel trade_signals (sinyal beli/jual)
CREATE TABLE trade_signals (
    id SERIAL PRIMARY KEY,
    prediction_id INTEGER NOT NULL REFERENCES model_predictions(id) ON DELETE CASCADE,
    symbol_id INTEGER NOT NULL REFERENCES symbols(id) ON DELETE CASCADE,
    signal VARCHAR(4) NOT NULL CHECK (signal IN ('BUY', 'SELL', 'WAIT')),
    price NUMERIC(18,8) NOT NULL,
    block_hash TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 5. Tabel blockchain_blocks (jejak audit)
CREATE TABLE blockchain_blocks (
    index INTEGER PRIMARY KEY,
    timestamp TIMESTAMPTZ NOT NULL,
    data JSONB NOT NULL,
    hash TEXT NOT NULL,
    previous_hash TEXT NOT NULL
);

-- ============================================
-- SEED DATA: simbol awal
-- ============================================
INSERT INTO symbols (ticker, name) VALUES
    ('ETH', 'Ethereum'),
    ('BTC', 'Bitcoin'),
    ('SOL', 'Solana');