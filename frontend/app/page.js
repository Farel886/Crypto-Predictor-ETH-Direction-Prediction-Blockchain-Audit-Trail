// app/page.js
import { supabase } from '@/lib/supabase';

async function getPrediction(ticker) {
  const { data, error } = await supabase
    .from('model_predictions')
    .select('*, symbols!inner(ticker)')
    .eq('symbols.ticker', ticker)
    .order('created_at', { ascending: false })
    .limit(1);

  if (error) {
    console.error('[getPrediction]', error.message);
    return null;
  }
  return data?.[0] ?? null;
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

export default async function Home() {
  const ticker = 'ETH';
  const [prediction, signals] = await Promise.all([
    getPrediction(ticker),
    getSignals(ticker),
  ]);

  return (
    <main className="p-8 max-w-4xl mx-auto">
      <h1 className="text-3xl font-bold mb-2">Crypto Predictor</h1>
      <p className="text-sm text-gray-500 mb-6">
        Data langsung dari Supabase (tanpa FastAPI)
      </p>

      <section className="mb-8 p-4 border rounded-lg">
        <h2 className="text-xl font-semibold mb-2">Prediksi {ticker}</h2>
        {prediction ? (
          <div className="space-y-1">
            <p>
              Arah:{' '}
              <strong
                className={
                  prediction.predicted_direction === 'up'
                    ? 'text-green-600'
                    : 'text-red-600'
                }
              >
                {prediction.predicted_direction?.toUpperCase() ?? '-'}
              </strong>
            </p>
            <p>
              Confidence:{' '}
              <strong>
                {prediction.probability !== undefined
                  ? `${(Number(prediction.probability) * 100).toFixed(2)}%`
                  : '-'}
              </strong>
            </p>
            <p className="text-sm text-gray-500">
              Timestamp data: {prediction.timestamp ?? '-'}
            </p>
            <p className="text-sm text-gray-500">
              Model: {prediction.model_version ?? '-'}
            </p>
          </div>
        ) : (
          <p className="text-gray-500">Tidak ada data prediksi.</p>
        )}
      </section>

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
                    {s.block_hash ? s.block_hash.slice(0, 12) + '...' : '-'}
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