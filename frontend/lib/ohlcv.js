// frontend/lib/ohlcv.js
import { supabase } from './supabase';

export async function getOhlcv(ticker, limit = 200) {
  const { data, error } = await supabase
    .from('ohlcv_data')
    .select('timestamp, open, high, low, close, volume, symbols!inner(ticker)')
    .eq('symbols.ticker', ticker)
    .order('timestamp', { ascending: false })
    .limit(limit);

  if (error) {
    console.error('[getOhlcv]', error.message);
    return [];
  }
  return (data ?? []).reverse();
}