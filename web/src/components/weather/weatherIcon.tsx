import React from 'react';
import { Cloud, CloudFog, CloudLightning, CloudRain, CloudSnow, Sun, CloudSun } from 'lucide-react';

export function weatherIcon(code: number | null | undefined, cls = 'w-5 h-5') {
  if (code === null || code === undefined) return <Cloud className={`${cls} text-slate-400`} aria-hidden="true" />;
  if (code >= 95) return <CloudLightning className={`${cls} text-violet-400`} aria-hidden="true" />;
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return <CloudSnow className={`${cls} text-sky-200`} aria-hidden="true" />;
  if (code >= 51) return <CloudRain className={`${cls} text-sky-400`} aria-hidden="true" />;
  if (code === 45 || code === 48) return <CloudFog className={`${cls} text-slate-400`} aria-hidden="true" />;
  if (code <= 1) return <Sun className={`${cls} text-amber-400`} aria-hidden="true" />;
  if (code === 2) return <CloudSun className={`${cls} text-amber-300`} aria-hidden="true" />;
  return <Cloud className={`${cls} text-slate-300`} aria-hidden="true" />;
}
