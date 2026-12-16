import React from 'react';
import { useApp } from '../../context/AppContext';
import { Cpu, ShieldCheck } from 'lucide-react';
import { fmtRound } from '../../utils/format';

export const ModelMatrix: React.FC = () => {
  const { location, weather } = useApp();

  return (
    <div className="glass-panel rounded-3xl p-6 border border-slate-200 dark:border-slate-800 space-y-4 transition-colors">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center space-x-3">
          <div className="p-2.5 rounded-2xl bg-saffron-500/10 text-saffron-600 dark:text-saffron-500 border border-saffron-500/20">
            <Cpu className="w-6 h-6" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">Numerical Weather Prediction Source</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {location ? `Active forecast model for ${location.name}` : 'Select a location to inspect NWP model details'}
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-2 text-xs text-slate-600 dark:text-slate-400 bg-slate-100 dark:bg-slate-900 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-800">
          <ShieldCheck className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
          <span>{weather?.model || 'Open-Meteo Best Match'}</span>
        </div>
      </div>

      {weather ? (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div className="p-3 rounded-2xl bg-slate-100/80 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
            <span className="text-slate-500 dark:text-slate-400 block">Temperature</span>
            <span className="text-base font-bold text-slate-900 dark:text-white">{fmtRound(weather.temperature, '°C')}</span>
          </div>
          <div className="p-3 rounded-2xl bg-slate-100/80 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
            <span className="text-slate-500 dark:text-slate-400 block">Rain Probability</span>
            <span className="text-base font-bold text-sky-600 dark:text-sky-400">
              {weather.rain_probability !== null ? `${weather.rain_probability}%` : 'N/A'}
            </span>
          </div>
          <div className="p-3 rounded-2xl bg-slate-100/80 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
            <span className="text-slate-500 dark:text-slate-400 block">Precipitation</span>
            <span className="text-base font-bold text-slate-800 dark:text-slate-200">
              {weather.rain !== null ? `${weather.rain} mm` : 'N/A'}
            </span>
          </div>
          <div className="p-3 rounded-2xl bg-slate-100/80 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
            <span className="text-slate-500 dark:text-slate-400 block">Wind Speed</span>
            <span className="text-base font-bold text-slate-800 dark:text-slate-200">
              {weather.wind_speed !== null ? `${weather.wind_speed} km/h` : 'N/A'}
            </span>
          </div>
        </div>
      ) : (
        <p className="text-xs text-slate-500 dark:text-slate-400">
          No live forecast loaded yet.
        </p>
      )}
    </div>
  );
};
