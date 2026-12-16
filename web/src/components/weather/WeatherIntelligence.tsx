import React, { useEffect, useState } from 'react';
import { useApp } from '../../context/AppContext';
import { fetchAqi, fetchRiskSummary } from '../../services/api';
import { AqiResponse, RiskResponse } from '../../types';
import { Activity, CloudRain, ShieldAlert } from 'lucide-react';

const levelClass = (level: string) => {
  if (level === 'RED') return 'bg-red-100 text-red-700 border-red-300';
  if (level === 'YELLOW') return 'bg-amber-100 text-amber-700 border-amber-300';
  if (level === 'GREEN') return 'bg-emerald-100 text-emerald-700 border-emerald-300';
  return 'bg-slate-100 text-slate-600 border-slate-300';
};

export const WeatherIntelligence: React.FC = () => {
  const { location } = useApp();
  const [aqi, setAqi] = useState<AqiResponse | null>(null);
  const [risks, setRisks] = useState<RiskResponse | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!location) return;
    setError('');
    Promise.all([
      fetchAqi(location.pincode ?? location.name, location.latitude, location.longitude),
      fetchRiskSummary(location.pincode ?? location.name, location.latitude, location.longitude),
    ])
      .then(([aqiData, riskData]) => {
        setAqi(aqiData);
        setRisks(riskData);
      })
      .catch((err) => setError(err?.message || 'Weather intelligence unavailable.'));
  }, [location]);

  if (!location) return null;

  return (
    <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <div className="glass-panel rounded-3xl p-6 border border-slate-200 dark:border-slate-800">
        <h3 className="font-bold text-base flex items-center gap-2">
          <Activity className="w-4 h-4 text-saffron-500" /> Air Quality
        </h3>
        {error && <p className="mt-3 text-xs text-red-500">{error}</p>}
        {aqi && (
          <div className="mt-4">
            <p className="text-3xl font-black">{aqi.available ? aqi.us_aqi ?? aqi.european_aqi : 'N/A'}</p>
            <p className="text-sm font-semibold">{aqi.category}</p>
            <p className="text-xs text-slate-500 mt-2">{aqi.health_guidance}</p>
            <p className="text-xs text-slate-400 mt-2">
              PM2.5: {aqi.pollutants.pm2_5_ugm3 ?? 'N/A'} · PM10: {aqi.pollutants.pm10_ugm3 ?? 'N/A'}
            </p>
          </div>
        )}
      </div>

      <div className="glass-panel rounded-3xl p-6 border border-slate-200 dark:border-slate-800">
        <h3 className="font-bold text-base flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-saffron-500" /> Weather Risk Indicators
        </h3>
        {risks && (
          <div className="grid grid-cols-2 gap-2 mt-4">
            {Object.entries(risks.risks).map(([name, risk]) => (
              <div key={name} className={`rounded-xl border p-3 ${levelClass(risk.level)}`}>
                <p className="text-xs font-bold uppercase">{name.replace('_', ' ')}</p>
                <p className="text-sm font-black">{risk.level}</p>
              </div>
            ))}
          </div>
        )}
        {risks && (
          <p className="mt-3 text-[11px] text-slate-500 flex items-center gap-1">
            <CloudRain className="w-3 h-3" /> {risks.basis}
          </p>
        )}
      </div>
    </section>
  );
};
