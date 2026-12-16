import React from 'react';
import { Calendar } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { fmtDay, fmtNum, fmtRound } from '../../utils/format';
import { EmptyState, ErrorCard, LoadingCard } from '../common/StatusStates';
import { weatherIcon } from './weatherIcon';

export const DailyForecastList: React.FC = () => {
  const { forecast, isLoadingWeather, weatherError, refreshWeather, location, t } = useApp();

  if (!forecast && isLoadingWeather) return <LoadingCard label="Loading 7-day forecast" lines={5} />;
  if (!forecast && weatherError) return <ErrorCard title="7-day forecast unavailable" message={weatherError} onRetry={() => location && refreshWeather(location.pincode ?? location.name, location.latitude, location.longitude)} />;
  const items = forecast?.daily ?? [];
  if (items.length === 0) return <EmptyState title="No 7-day forecast yet" message="Pick a location to see the week ahead." />;

  const allMax = items.map(d => d.temp_max).filter((v): v is number => v !== null);
  const allMin = items.map(d => d.temp_min).filter((v): v is number => v !== null);
  const lo = Math.min(...allMin, ...allMax), hi = Math.max(...allMax, ...allMin);
  const span = Math.max(1, hi - lo);

  return (
    <section aria-label={t('dailyForecast')} className="glass-panel rounded-3xl p-6 border border-slate-200 dark:border-slate-800 space-y-4 transition-colors duration-200">
      <div className="flex items-center justify-between">
        <h3 className="font-bold text-base text-slate-900 dark:text-white flex items-center gap-2">
          <Calendar className="w-4 h-4 text-saffron-500" aria-hidden="true" />
          <span>{t('dailyForecast')}</span>
        </h3>
        <span className="text-xs text-slate-500 dark:text-slate-400">{items.length}-day · {forecast?.source}</span>
      </div>
      <ul className="space-y-2.5">
        {items.map((item, idx) => {
          const left = item.temp_min !== null ? ((item.temp_min - lo) / span) * 100 : 0;
          const right = item.temp_max !== null ? ((item.temp_max - lo) / span) * 100 : 100;
          return (
            <li key={item.date} className="flex items-center gap-3 p-3.5 rounded-2xl bg-slate-100/80 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800/80">
              <div className="w-32 flex items-center space-x-2 shrink-0">
                {weatherIcon(item.weather_code)}
                <span className="font-bold text-sm text-slate-900 dark:text-slate-100">{fmtDay(item.date, idx)}</span>
              </div>
              <div className="flex-1 hidden sm:block min-w-0">
                <span className="text-xs text-slate-500 dark:text-slate-400 block truncate">{item.weather_desc ?? '—'}</span>
              </div>
              <div className="w-28 text-right text-xs shrink-0">
                <span className="font-semibold text-sky-600 dark:text-sky-400">{fmtRound(item.rain_probability, '%')} rain</span>
                <span className="block text-slate-500 dark:text-slate-400">{fmtNum(item.precipitation_sum, 1, ' mm')}</span>
              </div>
              <div className="w-40 flex items-center justify-end space-x-2 font-bold text-sm shrink-0">
                <span className="text-slate-400 dark:text-slate-500 text-xs">{fmtRound(item.temp_min, '°')}</span>
                <div className="w-14 h-1.5 rounded-full bg-slate-200 dark:bg-slate-800 relative" aria-hidden="true">
                  <div className="absolute h-full bg-gradient-to-r from-sky-400 to-saffron-500 rounded-full" style={{ left: `${left}%`, width: `${Math.max(6, right - left)}%` }} />
                </div>
                <span className="text-slate-900 dark:text-slate-100">{fmtRound(item.temp_max, '°')}</span>
                <span className="text-[10px] font-medium text-amber-600 dark:text-amber-400 w-10 text-right">UV {fmtNum(item.uv_index_max, 0)}</span>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
};
