import React from 'react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useApp } from '../../context/AppContext';
import { fmtDay } from '../../utils/format';

export const TemperatureChart: React.FC = () => {
  const { forecast } = useApp();
  const data = (forecast?.daily ?? []).slice(0, 5).map((day, index) => ({
    date: fmtDay(day.date, index),
    max: day.temp_max,
    min: day.temp_min,
  }));

  if (data.length === 0) return null;

  return (
    <section className="glass-panel rounded-3xl p-6 border border-slate-200 dark:border-slate-800">
      <h3 className="font-bold text-base text-slate-900 dark:text-white mb-4">
        5-Day Temperature Trend
      </h3>
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 8, left: -20, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
            <XAxis dataKey="date" tick={{ fontSize: 12 }} />
            <YAxis tick={{ fontSize: 12 }} unit="°C" />
            <Tooltip formatter={(value) => `${value}°C`} />
            <Line type="monotone" dataKey="max" name="Max" stroke="#f97316" strokeWidth={3} />
            <Line type="monotone" dataKey="min" name="Min" stroke="#0ea5e9" strokeWidth={3} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
};
