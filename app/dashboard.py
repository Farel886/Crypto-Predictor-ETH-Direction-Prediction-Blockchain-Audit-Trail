"""
app/dashboard.py
Dashboard Streamlit: grafik candle + volume per candle + deteksi outlier.
Mendukung deploy di Streamlit Cloud (baca secrets) dan lokal (baca .env).
Jalankan lokal: streamlit run app/dashboard.py
"""
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sklearn.ensemble import IsolationForest

from database.client import get_ohlcv, get_predictions, get_signals

st.set_page_config(page_title="Crypto Predictor", page_icon="📈", layout="wide")
st.title("📈 Crypto Predictor")
st.caption("Candle + volume per candle + deteksi outlier (Isolation Forest)")

# Sidebar
ticker = st.sidebar.selectbox("Symbol", ["ETH", "BTC", "SOL"])
limit = st.sidebar.slider("Jumlah baris OHLCV", 100, 2000, 500)
show_outliers = st.sidebar.checkbox("Tampilkan outlier di grafik", value=True)
contamination = st.sidebar.slider(
    "Sensitivitas outlier (contamination)", 0.01, 0.10, 0.03, 0.01,
    help="Makin besar, makin banyak bar yang dianggap outlier."
)

# Ambil data
with st.spinner("Loading data..."):
    try:
        ohlcv = get_ohlcv(ticker, limit=limit, latest=True)
        preds = get_predictions(ticker, limit=5)
        signals = get_signals(ticker, limit=20)
    except Exception as e:
        st.error(f"Gagal mengambil data dari Supabase: {e}")
        st.stop()

if not ohlcv:
    st.error(f"Data OHLCV untuk {ticker} kosong.")
    st.stop()

df = pd.DataFrame(ohlcv)
df["timestamp"] = pd.to_datetime(df["timestamp"])
df = df.sort_values("timestamp").set_index("timestamp")
df = df[["open", "high", "low", "close", "volume"]].astype(float)

# ============================================
# DETEKSI OUTLIER (Isolation Forest)
# ============================================
features = df[["open", "high", "low", "close", "volume"]].copy()
features["return_1"] = df["close"].pct_change().fillna(0)
features["range"] = (df["high"] - df["low"]) / df["close"]

iso = IsolationForest(
    contamination=contamination,
    random_state=42,
    n_estimators=100,
)
df["outlier"] = iso.fit_predict(features) == -1

n_outliers = int(df["outlier"].sum())

# ============================================
# METRIK UTAMA
# ============================================
col1, col2, col3, col4 = st.columns(4)
last_price = float(df["close"].iloc[-1])
prev_price = float(df["close"].iloc[-2]) if len(df) > 1 else last_price
change = (last_price - prev_price) / prev_price * 100 if prev_price else 0.0

col1.metric("Harga terakhir", f"${last_price:,.2f}", f"{change:+.2f}%")
col2.metric("Data terakhir", df.index[-1].strftime("%d %b %Y %H:%M"))
col3.metric("Outlier terdeteksi", f"{n_outliers} bar", f"{n_outliers/len(df)*100:.1f}%")

if preds:
    p = preds[0]
    col4.metric(
        "Prediksi",
        str(p.get("predicted_direction", "—")).upper(),
        f"conf {float(p.get('probability', 0))*100:.1f}%",
    )
else:
    col4.metric("Prediksi", "—")

# ============================================
# GRAFIK: CANDLE + VOLUME PER CANDLE
# ============================================
st.subheader("Grafik Harga + Volume per Candle")

fig = make_subplots(
    rows=2, cols=1,
    shared_xaxes=True,
    vertical_spacing=0.03,
    row_heights=[0.7, 0.3],
    subplot_titles=("Harga", "Volume per candle"),
)

fig.add_trace(
    go.Candlestick(
        x=df.index,
        open=df["open"], high=df["high"], low=df["low"], close=df["close"],
        name=ticker,
        increasing_line_color="#26a69a",
        decreasing_line_color="#ef5350",
    ),
    row=1, col=1,
)

colors = np.where(df["close"] >= df["open"], "#26a69a", "#ef5350")
fig.add_trace(
    go.Bar(
        x=df.index,
        y=df["volume"],
        name="Volume",
        marker_color=colors,
        opacity=0.6,
    ),
    row=2, col=1,
)

if show_outliers and n_outliers > 0:
    outlier_df = df[df["outlier"]]
    fig.add_trace(
        go.Scatter(
            x=outlier_df.index,
            y=outlier_df["high"] * 1.005,
            mode="markers",
            marker=dict(symbol="x", size=10, color="orange"),
            name="Outlier",
            hovertemplate="Outlier<br>%{x}<br>High: %{y:.2f}<extra></extra>",
        ),
        row=1, col=1,
    )

fig.update_layout(
    xaxis_rangeslider_visible=False,
    height=650,
    margin=dict(l=0, r=0, t=30, b=0),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    hovermode="x unified",
)
fig.update_yaxes(title_text="Harga (USDT)", row=1, col=1)
fig.update_yaxes(title_text="Volume", row=2, col=1)

st.plotly_chart(fig, use_container_width=True)

# ============================================
# TABEL OUTLIER
# ============================================
with st.expander(f"Lihat {n_outliers} bar yang terdeteksi outlier"):
    if n_outliers > 0:
        outlier_df = df[df["outlier"]].copy()
        outlier_df["return_1"] = outlier_df["close"].pct_change()
        st.dataframe(
            outlier_df[["open", "high", "low", "close", "volume"]],
            use_container_width=True,
        )
        st.caption(
            "Bar ini punya kombinasi harga/volume yang 'tidak biasa' menurut Isolation Forest. "
            "Bisa jadi karena berita, flash crash, atau data yang perlu dicek."
        )
    else:
        st.info("Tidak ada outlier dengan sensitivitas saat ini.")

# ============================================
# RIWAYAT SINYAL
# ============================================
st.subheader("Riwayat Sinyal")
if signals:
    sig_df = pd.DataFrame(signals)

    def shorten_hash(x):
        if isinstance(x, str) and x:
            return x[:12] + "..."
        return "—"

    sig_df["block_hash_short"] = sig_df["block_hash"].apply(shorten_hash)

    # Pastikan kolom yang ditampilkan ada
    cols_to_show = ["id", "signal", "price", "block_hash_short", "created_at"]
    cols_available = [c for c in cols_to_show if c in sig_df.columns]
    st.dataframe(sig_df[cols_available], use_container_width=True)
else:
    st.info("Belum ada sinyal.")

# ============================================
# RIWAYAT PREDIKSI
# ============================================
st.subheader("Riwayat Prediksi")
if preds:
    pred_df = pd.DataFrame(preds)
    cols_to_show = ["id", "predicted_direction", "probability", "model_version", "timestamp"]
    cols_available = [c for c in cols_to_show if c in pred_df.columns]
    st.dataframe(pred_df[cols_available], use_container_width=True)
else:
    st.info("Belum ada prediksi.")