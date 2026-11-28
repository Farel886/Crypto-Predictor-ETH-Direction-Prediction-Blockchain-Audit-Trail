// app/page.js
import { supabase } from '@/lib/supabase';
import { getOhlcv } from '@/lib/ohlcv';
import CandleChart from './CandleChart';

const AVAILABLE_MODELS = ['xgb', 'rf', 'logreg'];
const AVAILABLE_TICKERS = ['ETH', 'BTC', 'SOL'];
const MODEL_LABELS = { xgb: 'XGBoost', rf: 'Random Forest', logreg: 'Logistic Regression' };

async function getPrediction(ticker, modelName) {
  const { data, error } = await supabase
    .from('model_predictions')
    .select('*, symbols!inner(ticker)')
    .eq('symbols.ticker', ticker)
    .ilike('model_version', `${modelName}-%`)
    .order('created_at', { ascending: false })
    .limit(1);

  if (error) {
    console.error('[getPrediction]', error.message);
    return null;
  }
  return data?.[0] ?? null;
}

async function getAllPredictions(ticker) {
  return Promise.all(
    AVAILABLE_MODELS.map(async (m) => {
      const pred = await getPrediction(ticker, m);
      return { model: m, label: MODEL_LABELS[m], prediction: pred };
    })
  );
}

async function getSignals(ticker) {
  const { data, error } = await supabase
    .from('trade_signals')
    .select('*, symbols!inner(ticker)')
    .eq('symbols.ticker', ticker)
    .order('created_at', { ascending: false })
    .limit(5);

  if (error) {
    console.error('[getSignals]', error.message);
    return [];
  }
  return data ?? [];
}

function formatPrice(value) {
  if (value === null || value === undefined) return '-';
  const num = Number(value);
  if (Number.isNaN(num)) return '-';
  return num.toLocaleString('en-US', { maximumFractionDigits: 2 });
}

function shortenHash(x) {
  if (typeof x === 'string' && x) return x.slice(0, 12) + '...';
  return '—';
}

function consensusSummary(predictions) {
  const valid = predictions.filter((p) => p.prediction);
  if (valid.length === 0) {
    return {
      label: 'Belum ada data',
      tone: 'gray',
      detail: 'Jalankan prediksi untuk setidaknya satu model.',
    };
  }
  const ups = valid.filter((p) => p.prediction.predicted_direction === 'up').length;
  const downs = valid.filter((p) => p.prediction.predicted_direction === 'down').length;

  if (ups === valid.length) {
    return {
      label: 'KONSENSUS: UP',
      tone: 'green',
      detail: `Semua ${valid.length} model memprediksi naik.`,
    };
  }
  if (downs === valid.length) {
    return {
      label: 'KONSENSUS: DOWN',
      tone: 'red',
      detail: `Semua ${valid.length} model memprediksi turun.`,
    };
  }
  const majority = ups > downs ? 'UP' : 'DOWN';
  const count = Math.max(ups, downs);
  return {
    label: `MAYORITAS: ${majority}`,
    tone: 'yellow',
    detail: `${count} dari ${valid.length} model memprediksi ${majority.toLowerCase()}. Model lain berbeda arah — pasar sedang ambigu.`,
  };
}

const toneClasses = {
  green: 'bg-green-50 border-green-300 text-green-800',
  red: 'bg-red-50 border-red-300 text-red-800',
  yellow: 'bg-yellow-50 border-yellow-300 text-yellow-800',
  gray: 'bg-gray-50 border-gray-300 text-gray-700',
};

export default async function Home({ searchParams }) {
  const params = await searchParams;
  const ticker = (params?.ticker ?? 'ETH').toUpperCase();
  const modelName = (params?.model ?? 'xgb').toLowerCase();

  const [prediction, signals, ohlcv, allPredictions] = await Promise.all([
    getPrediction(ticker, modelName),
    getSignals(ticker),
    getOhlcv(ticker, 200),
    getAllPredictions(ticker),
  ]);

  const consensus = consensusSummary(allPredictions);

  return (
    <main className="p-8 max-w-5xl mx-auto">
      <h1 className="text-3xl font-bold mb-2">Crypto Predictor</h1>
      <p className="text-sm text-gray-500 mb-6">Data langsung dari Supabase</p>

      {/* Pemilih ticker & model */}
      <section className="flex flex-wrap gap-4 mb-6">
        <div>
          <label className="block text-sm text-gray-600 mb-1">Symbol</label>
          <div className="flex gap-2">
            {AVAILABLE_TICKERS.map((t) => (
              <a
                key={t}
                href={`/?ticker=${t}&model=${modelName}`}
                className={`px-3 py-1 rounded border text-sm ${
                  t === ticker
                    ? 'bg-blue-600 text-white border-blue-600'
                    : 'bg-white text-gray-700 border-gray-300'
                }`}
              >
                {t}
              </a>
            ))}
          </div>
        </div>

        <div>
          <label className="block text-sm text-gray-600 mb-1">
            Model (untuk kartu prediksi)
          </label>
          <div className="flex gap-2">
            {AVAILABLE_MODELS.map((m) => (
              <a
                key={m}
                href={`/?ticker=${ticker}&model=${m}`}
                className={`px-3 py-1 rounded border text-sm uppercase ${
                  m === modelName
                    ? 'bg-green-600 text-white border-green-600'
                    : 'bg-white text-gray-700 border-gray-300'
                }`}
              >
                {m}
              </a>
            ))}
          </div>
        </div>
      </section>

      {/* Metrik utama */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        <div className="p-4 border rounded-lg">
          <p className="text-sm text-gray-500">
            Prediksi {ticker} ({modelName.toUpperCase()})
          </p>
          {prediction ? (
            <>
              <p
                className={`text-2xl font-bold ${
                  prediction.predicted_direction === 'up'
                    ? 'text-green-600'
                    : 'text-red-600'
                }`}
              >
                {prediction.predicted_direction?.toUpperCase() ?? '-'}
              </p>
              <p className="text-sm text-gray-500">
                Confidence:{' '}
                {prediction.probability !== undefined
                  ? `${(Number(prediction.probability) * 100).toFixed(2)}%`
                  : '-'}
              </p>
              <p className="text-xs text-gray-400">
                model: {prediction.model_version}
              </p>
            </>
          ) : (
            <p className="text-gray-500">
              Belum ada prediksi untuk model ini. Jalankan:{' '}
              <code className="bg-gray-100 px-1">
                python ml/predict.py {ticker} {modelName}
              </code>
            </p>
          )}
        </div>

        <div className="p-4 border rounded-lg">
          <p className="text-sm text-gray-500">Harga terakhir</p>
          <p className="text-2xl font-bold">
            ${formatPrice(ohlcv[ohlcv.length - 1]?.close)}
          </p>
          <p className="text-sm text-gray-500">
            {ohlcv[ohlcv.length - 1]?.timestamp ?? '-'}
          </p>
        </div>

        <div className="p-4 border rounded-lg">
          <p className="text-sm text-gray-500">Model version</p>
          <p className="text-2xl font-bold">{prediction?.model_version ?? '-'}</p>
          <p className="text-sm text-gray-500">
            {prediction?.timestamp ?? '-'}
          </p>
        </div>
      </section>

      {/* Konsensus model */}
      <section className="mb-8 p-4 border rounded-lg">
        <h2 className="text-xl font-semibold mb-2">Konsensus Model</h2>
        <div className={`p-3 border rounded mb-4 ${toneClasses[consensus.tone]}`}>
          <p className="font-semibold">{consensus.label}</p>
          <p className="text-sm mt-1">{consensus.detail}</p>
        </div>

        <table className="w-full text-sm">
          <thead>
            <tr className="border-b text-left">
              <th className="py-1">Model</th>
              <th className="py-1">Arah</th>
              <th className="py-1">Confidence</th>
              <th className="py-1">Timestamp Data</th>
            </tr>
          </thead>
          <tbody>
            {allPredictions.map(({ model, label, prediction: p }) => (
              <tr key={model} className="border-b">
                <td className="py-1 font-medium">{label}</td>
                <td className="py-1">
                  {p ? (
                    <span
                      className={
                        p.predicted_direction === 'up'
                          ? 'text-green-600 font-semibold'
                          : 'text-red-600 font-semibold'
                      }
                    >
                      {p.predicted_direction?.toUpperCase()}
                    </span>
                  ) : (
                    <span className="text-gray-400">—</span>
                  )}
                </td>
                <td className="py-1">
                  {p && p.probability !== undefined
                    ? `${(Number(p.probability) * 100).toFixed(2)}%`
                    : '—'}
                </td>
                <td className="py-1 text-xs text-gray-500">
                  {p?.timestamp ?? '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="mt-4 text-sm text-gray-600 space-y-2">
          <p className="font-semibold text-gray-800">
            Kenapa tiap model bisa berbeda arah?
          </p>
          <ul className="list-disc list-inside space-y-1">
            <li>
              <strong>Logistic Regression</strong> mencari hubungan linear — cenderung
              konservatif dan sering condong ke satu arah saat pasar tidak jelas.
            </li>
            <li>
              <strong>Random Forest</strong> menggabungkan banyak pohon keputusan — bisa
              menangkap pola lokal yang berbeda-beda, sehingga arahnya lebih bervariasi.
            </li>
            <li>
              <strong>XGBoost</strong> membangun model secara bertahap (boosting) — agresif
              menangkap pola kompleks, tapi juga lebih sensitif terhadap noise.
            </li>
            <li>
              Ketika model <strong>sepakat</strong>, keyakinan terhadap arah tersebut lebih
              tinggi. Ketika <strong>berbeda</strong>, itu tanda pasar sedang ambigu —
              sebaiknya tunggu (WAIT) daripada memaksa trading.
            </li>
          </ul>
          <p className="text-xs text-gray-500">
            Catatan: konsensus bukan jaminan profit. Selalu cek hasil backtest walk-forward —
            model dengan akurasi ~52% tetap bisa salah.
          </p>
        </div>
      </section>

      {/* Grafik candle */}
      <section className="mb-8 p-4 border rounded-lg">
        <h2 className="text-xl font-semibold mb-2">
          Grafik Harga + Volume ({ticker})
        </h2>
        {ohlcv.length > 0 ? (
          <CandleChart data={ohlcv} />
        ) : (
          <p className="text-gray-500">Data OHLCV kosong.</p>
        )}
      </section>

      {/* Riwayat sinyal */}
      <section className="p-4 border rounded-lg">
        <h2 className="text-xl font-semibold mb-2">Sinyal Terakhir</h2>
        {signals.length > 0 ? (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left">
                <th className="py-1">Sinyal</th>
                <th className="py-1">Harga</th>
                <th className="py-1">Block Hash</th>
                <th className="py-1">Waktu</th>
              </tr>
            </thead>
            <tbody>
              {signals.map((s) => (
                <tr key={s.id} className="border-b">
                  <td className="py-1 font-medium">{s.signal}</td>
                  <td className="py-1">${formatPrice(s.price)}</td>
                  <td className="py-1 text-xs text-gray-500 font-mono">
                    {shortenHash(s.block_hash)}
                  </td>
                  <td className="py-1 text-xs text-gray-500">
                    {s.created_at ?? '-'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="text-gray-500">Belum ada sinyal.</p>
        )}
      </section>
    </main>
  );
}