import React, { useCallback, useEffect, useState } from 'react';
import { BarChart3, CloudRain, Info, Thermometer } from 'lucide-react';
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { useApp } from '../../context/AppContext';
import { fetchClimateTrend } from '../../services/api';
import { ClimateTrend } from '../../types';
import { EmptyState, ErrorCard, LoadingCard } from '../common/StatusStates';

export const ClimateAnalytics: React.FC = () => {
  const { location } = useApp();
  const [data, setData] = useState<ClimateTrend | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!location) return;
    setLoading(true);
    setError(null);
    try {
      setData(await fetchClimateTrend(undefined, location.latitude, location.longitude));
    } catch (e: any) {
      setData(null);
      setError(e?.message || 'Could not load climate data.');
    } finally {
      setLoading(false);
    }
  }, [location?.latitude, location?.longitude]);

  useEffect(() => { void load(); }, [load]);

  if (!location) return <EmptyState title="No location selected" message="Choose a location to see its climate history." />;
  if (loading && !data) return <LoadingCard label="Loading climate history (this can take several seconds)" lines={5} />;
  if (error) return <ErrorCard title="Climate history unavailable" message={error} onRetry={load} />;
  if (!data) return null;

  const yearly = data.yearly.filter(y => y.mean_temp_c !== null);
  const temps = yearly.map(y => y.mean_temp_c as number);
  const domain: [number, number] = temps.length ? [Math.floor(Math.min(...temps) - 0.5), Math.ceil(Math.max(...temps) + 0.5)] : [0, 40];
  const monthly = data.monthly.map(m => ({
    month: m.month,
    rainfall: m.latest_year_rainfall_mm,
    normal: m.normal_rainfall_mm,
  }));
  const annualNormal = data.monthly.reduce((a, m) => a + (m.normal_rainfall_mm ?? 0), 0);
  const tooltipStyle = { backgroundColor: '#ffffff', borderColor: '#cbd5e1', borderRadius: '0.75rem', color: '#0f172a' };

  return (
    <div className="space-y-6">
      <div className="glass-panel rounded-3xl p-6 border border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center space-x-3">
          <div className="p-2.5 rounded-2xl bg-saffron-500/10 text-saffron-600 dark:text-saffron-500 border border-saffron-500/20">
            <BarChart3 className="w-6 h-6" aria-hidden="true" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-slate-900 dark:text-white">Climate history for {location.name}</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Last {data.yearly.length} years vs {data.baseline_period} average
            </p>
          </div>
        </div>
        <div className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-400 bg-slate-100 dark:bg-slate-900 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 max-w-md">
          <Info className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{data.source}</span>
        </div>
      </div>

      <section className="glass-panel rounded-3xl p-6 border border-slate-200 dark:border-slate-800 space-y-4" aria-label="Mean annual temperature">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <h3 className="font-bold text-base text-slate-900 dark:text-white flex items-center gap-2">
            <Thermometer className="w-4 h-4 text-saffron-500" aria-hidden="true" />
            <span>Mean annual temperature (°C)</span>
          </h3>
          <span className="text-xs font-semibold text-saffron-600 dark:text-saffron-400">
            {data.trend_c_per_decade === null
              ? 'Trend not available'
              : `Trend ${data.trend_c_per_decade > 0 ? '+' : ''}${data.trend_c_per_decade} °C per decade (${data.trend_period})`}
          </span>
        </div>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={yearly}>
              <defs>
                <linearGradient id="tempGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#ff9933" stopOpacity={0.4} />
                  <stop offset="95%" stopColor="#ff9933" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="year" stroke="#64748b" fontSize={12} />
              <YAxis stroke="#64748b" fontSize={12} domain={domain} />
              <Tooltip contentStyle={tooltipStyle} formatter={(v: number) => [`${v} °C`, 'Mean temp']} />
              <Area type="monotone" dataKey="mean_temp_c" stroke="#ff9933" strokeWidth={3} fill="url(#tempGrad)" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        {data.baseline_mean_temp_c !== null && (
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {data.baseline_period} baseline mean: {data.baseline_mean_temp_c} °C. Latest year anomaly:{' '}
            {data.yearly[data.yearly.length - 1]?.anomaly_c ?? '—'} °C.
          </p>
        )}
      </section>

      <section className="glass-panel rounded-3xl p-6 border border-slate-200 dark:border-slate-800 space-y-4" aria-label="Monthly rainfall">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <h3 className="font-bold text-base text-slate-900 dark:text-white flex items-center gap-2">
            <CloudRain className="w-4 h-4 text-sky-500" aria-hidden="true" />
            <span>Monthly rainfall: {data.latest_complete_year} vs {data.baseline_period} average (mm)</span>
          </h3>
          <span className="text-xs font-semibold text-sky-600 dark:text-sky-400">Average annual total ≈ {Math.round(annualNormal)} mm</span>
        </div>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={monthly}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="month" stroke="#64748b" fontSize={12} />
              <YAxis stroke="#64748b" fontSize={12} />
              <Tooltip contentStyle={tooltipStyle} />
              <Legend />
              <Bar dataKey="rainfall" fill="#38bdf8" radius={[4, 4, 0, 0]} name={`${data.latest_complete_year}`} />
              <Bar dataKey="normal" fill="#94a3b8" radius={[4, 4, 0, 0]} name={`${data.baseline_period} average`} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>
    </div>
  );
};
