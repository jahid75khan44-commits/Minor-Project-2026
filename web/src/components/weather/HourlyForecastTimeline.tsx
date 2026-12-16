import React from 'react';
import { Thermometer } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { fmtHour, fmtNum, fmtRound } from '../../utils/format';
import { EmptyState, ErrorCard, LoadingCard } from '../common/StatusStates';
import { weatherIcon } from './weatherIcon';

export const HourlyForecastTimeline: React.FC = () => {
  const { forecast, isLoadingWeather, weatherError, refreshWeather, location, t } = useApp();

  if (!forecast && isLoadingWeather) return <LoadingCard label="Loading hourly forecast" />;
  if (!forecast && weatherError) return <ErrorCard title="Hourly forecast unavailable" message={weatherError} onRetry={() => location && refreshWeather(location.pincode ?? location.name, location.latitude, location.longitude)} />;
  const items = forecast?.hourly ?? [];
  if (items.length === 0) return <EmptyState title="No hourly forecast yet" message="Pick a location to see the next 24 hours." />;

  const next24 = items.slice(0, 24);
  return (
    <section aria-label={t('hourlyForecast')} className="glass-panel rounded-3xl p-6 border border-slate-200 dark:border-slate-800 space-y-4 transition-colors duration-200">
      <div className="flex items-center justify-between">
        <h3 className="font-bold text-base text-slate-900 dark:text-white flex items-center gap-2">
          <Thermometer className="w-4 h-4 text-saffron-500" aria-hidden="true" />
          <span>{t('hourlyForecast')}</span>
        </h3>
        <span className="text-xs text-slate-500 dark:text-slate-400">Next 24 hours · {forecast?.source}</span>
      </div>
      <ul className="flex space-x-3 overflow-x-auto pb-2 pt-1 scrollbar-thin">
        {next24.map((item) => {
          const peak = (item.rain_probability ?? 0) >= 75;
          return (
            <li
              key={item.time}
              className={`flex-none w-24 p-3 rounded-2xl border text-center space-y-1.5 ${
                peak ? 'bg-sky-50 dark:bg-sky-950/60 border-sky-300 dark:border-sky-500/60 shadow-md'
                     : 'bg-slate-100/80 dark:bg-slate-900/60 border-slate-200 dark:border-slate-800/80'
              }`}
              title={item.weather_desc ?? undefined}
            >
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 block">{fmtHour(item.time)}</span>
              <div className="flex justify-center">{weatherIcon(item.weather_code)}</div>
              <span className="text-base font-bold text-slate-900 dark:text-white block">{fmtRound(item.temperature, '°C')}</span>
              <div className="text-[11px] font-semibold text-sky-600 dark:text-sky-400">{fmtRound(item.rain_probability, '%')} rain</div>
              <div className="text-[10px] text-slate-500 dark:text-slate-400">{fmtNum(item.rain_mm, 1, ' mm')}</div>
            </li>
          );
        })}
      </ul>
    </section>
  );
};
