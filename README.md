# Crypto Predictor — ETH Direction Prediction + Blockchain Audit Trail

Project prediksi arah harga ETH (naik/turun) menggunakan machine learning, dengan sinyal trading BUY/SELL/WAIT, audit trail blockchain sederhana, backtest walk-forward, dan REST API.

> ⚠️ **Disclaimer:** Project ini untuk pembelajaran dan eksperimen. Model belum punya edge yang terbukti — lihat bagian [Hasil Backtest](#hasil-backtest). **Jangan gunakan untuk trading dengan uang sungguhan.**

---

## Fitur

- 📊 **Data historis ETH** 2020–2026 (60.000+ baris OHLCV 1 jam) di Supabase (PostgreSQL)
- 🤖 **Model Random Forest** untuk prediksi arah (naik/turun) 1 jam ke depan
- 📈 **Sinyal trading** BUY/SELL/WAIT berbasis ambang batas probabilitas
- 🔗 **Blockchain sederhana** sebagai audit trail — setiap sinyal dicatat di blok dengan hash SHA-256
- 🧪 **Backtest walk-forward** yang jujur (tanpa data leakage)
- 🌐 **REST API** (FastAPI) dengan dokumentasi Swagger otomatis

---

## Arsitektur
Data (Supabase/Postgres)
↓
Feature Engineering (return, MA, volatility, volume)
↓
Random Forest → Prediksi arah (up/down)
↓
Ambang batas → Sinyal BUY / SELL / WAIT
↓
Blockchain (audit trail) + Tabel trade_signals
↓
FastAPI (endpoint prediksi, sinyal, OHLCV)

text

### Skema Database (PK/FK)

| Tabel | Primary Key | Foreign Key |
|---|---|---|
| `symbols` | `id` | — |
| `ohlcv_data` | `id` | `symbol_id → symbols.id` |
| `model_predictions` | `id` | `symbol_id → symbols.id` |
| `trade_signals` | `id` | `prediction_id → model_predictions.id`, `symbol_id → symbols.id` |
| `blockchain_blocks` | `index` | — |

---

## Struktur Folder
crypto-predictor/
├── .env # Kredensial Supabase (jangan di-commit)
├── requirements.txt
├── data/
│ ├── raw/ # Data mentah (Parquet)
│ ├── proses/ # Data setelah preprocessing
│ └── scripts/
│ ├── download.py # Import data dari Parquet ke Supabase
│ └── update_vision_rest.py # Update data via data-api.binance.vision
├── database/
│ ├── schema.sql # DDL tabel + seed
│ └── client.py # Wrapper supabase-py
├── ml/
│ ├── train.py # Latih model (split waktu 80/20)
│ ├── predict.py # Prediksi data terbaru
│ ├── generate_signal.py # Probabilitas → sinyal
│ ├── backtest.py # Backtest walk-forward
│ └── models/ # Model tersimpan (.pkl)
├── blockchain/
│ ├── block.py # Class Block (hash SHA-256)
│ ├── chain.py # Class SimpleBlockchain
│ └── recorder.py # Catat sinyal ke blockchain
├── app/
│ ├── main.py # Entry point FastAPI
│ └── routes.py # Endpoint API
└── tests/ # (opsional)

text

---

## Setup

### 1. Prasyarat

- Python 3.10+
- Akun [Supabase](https://supabase.com) (gratis)

### 2. Clone & Install

```bash
git clone <repo-url>
cd crypto-predictor
pip install -r requirements.txt
3. Konfigurasi .env
Buat file .env di root project:

env
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_KEY=<anon-public-key>
Ambil dari Supabase → Project Settings → API.

4. Setup Database
Buka Supabase → SQL Editor, jalankan isi database/schema.sql. Ini membuat 5 tabel + seed data symbol (ETH, BTC, SOL).

Jika muncul error RLS saat insert/select, jalankan:

sql
ALTER TABLE symbols DISABLE ROW LEVEL SECURITY;
ALTER TABLE ohlcv_data DISABLE ROW LEVEL SECURITY;
ALTER TABLE model_predictions DISABLE ROW LEVEL SECURITY;
ALTER TABLE trade_signals DISABLE ROW LEVEL SECURITY;
ALTER TABLE blockchain_blocks DISABLE ROW LEVEL SECURITY;
5. Import Data
Unduh dataset ETH OHLCV (Parquet) dari Zenodo, letakkan ETH_OHLCV_1h.parquet di root project, lalu:

bash
python data/scripts/download.py
Untuk update data terbaru (via mirror Binance yang tidak diblokir):

bash
python data/scripts/update_vision_rest.py
Cara Menjalankan
Latih Model
bash
python ml/train.py
Output: akurasi test, classification report, feature importance. Model disimpan di ml/models/rf_eth_1h.pkl.

Prediksi
bash
python ml/predict.py
Mengambil 200 baris terbaru, menghitung fitur, memprediksi arah, menyimpan ke model_predictions.

Generate Sinyal
bash
python ml/generate_signal.py
Mengubah prediksi terbaru jadi sinyal BUY/SELL/WAIT (threshold: P(up) ≥ 0.60 → BUY, ≤ 0.40 → SELL, else WAIT).

Catat ke Blockchain
bash
python blockchain/recorder.py
Mencatat sinyal yang belum punya block_hash ke blockchain, lalu memverifikasi integritas chain.

Backtest
bash
python ml/backtest.py
Backtest walk-forward: hanya di periode test (20% terakhir), eksekusi sinyal di bar berikutnya.

Jalankan API
bash
uvicorn app.main:app --reload
Buka http://127.0.0.1:8000/docs untuk Swagger UI.

Endpoint API
Method	Endpoint	Deskripsi
GET	/	Info API
GET	/health	Health check
GET	/predict/{ticker}	Prediksi terbaru
GET	/signals/{ticker}?limit=N	Riwayat sinyal
GET	/ohlcv/{ticker}?limit=N	Data OHLCV terbaru
Contoh:

bash
curl http://127.0.0.1:8000/predict/ETH
Hasil Backtest
In-Sample (data leakage — tidak valid)
Metrik	Nilai
Return strategi	+36.223%
Return buy&hold	+1.368%
Win rate	70,3%
Jumlah trade	903
Hasil ini menyesatkan karena model diuji pada data yang sama dengan data training.

Walk-Forward (valid — hasil sebenarnya)
Metrik	Nilai
Periode test	2025-04-06 – 2026-07-30
Return strategi	−36,86%
Return buy&hold	+21,84%
Selisih	−58,69%
Win rate	53,3%
Jumlah trade	121
Max drawdown	−67,98%
Kesimpulan: Model dengan akurasi 52% tidak punya edge nyata untuk trading. Strategi kalah jauh dari buy-and-hold. Ini temuan yang jujur dan justru lebih berharga daripada angka in-sample yang bagus.

Keterbatasan & Catatan
Akurasi model hanya ~52% — hampir setara random untuk prediksi 1 jam.

Model reaktif, bukan prediktif — prediksi DOWN muncul setelah tren turun terjadi, bukan sebelumnya.

Blockchain ini bukan blockchain produksi — tidak ada konsensus, jaringan desentralisasi, atau proof-of-work. Hanya struktur data berantai dengan hash untuk audit trail.

RLS dimatikan untuk development. Jangan dipakai di produksi tanpa policy yang proper.

Data Binance diambil via data-api.binance.vision karena api.binance.com diblokir di beberapa jaringan.

Ide Pengembangan Lanjutan
□ Tambah fitur teknikal (RSI, MACD, Bollinger Bands)
□ Coba model lain (XGBoost, LightGBM, LSTM)
□ Prediksi horizon lebih panjang (4h, 1d)
□ Long-short strategy (short saat prediksi DOWN)
□ Walk-forward dengan retraining periodik
□ Unit tests untuk blockchain dan sinyal
□ Frontend dashboard (React/Next.js)
Lisensi
MIT — bebas dipakai untuk pembelajaran.

text

### Setelah Itu

Tinggal **tests** kalau mau. Tests berguna buat memastikan:
- Blockchain mendeteksi tamper (kalau data blok diubah, `verify_chain` gagal)
- Ambang batas sinyal benar (P(up) ≥ 0.60 → BUY, ≤ 0.40 → SELL, else WAIT)

Mau lanjut ke tests, atau README-nya sudah cukup? 🚀