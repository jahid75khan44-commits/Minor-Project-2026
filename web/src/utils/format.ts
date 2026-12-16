/** Display helpers. null/undefined from the API always renders as "—", never as an invented value. */
export const DASH = '—';

export function fmtNum(v: number | null | undefined, digits = 0, unit = ''): string {
  if (v === null || v === undefined || Number.isNaN(v)) return DASH;
  return `${v.toFixed(digits)}${unit}`;
}

export function fmtRound(v: number | null | undefined, unit = ''): string {
  return fmtNum(v === null || v === undefined ? v : Math.round(v), 0, unit);
}

/** API returns local ISO strings like 2026-12-14T10:00 (no timezone). Parse as plain local parts. */
function parts(iso: string) {
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/.exec(iso);
  if (!m) return null;
  return { y: +m[1], mo: +m[2], d: +m[3], h: m[4] ? +m[4] : 0, mi: m[5] ? +m[5] : 0 };
}

export function fmtHour(iso: string): string {
  const p = parts(iso);
  if (!p) return iso;
  const h12 = p.h % 12 === 0 ? 12 : p.h % 12;
  return `${h12} ${p.h < 12 ? 'AM' : 'PM'}`;
}

export function fmtTime(iso: string | null | undefined): string {
  if (!iso) return DASH;
  const p = parts(iso.includes('T') ? iso : `1970-01-01T${iso}`);
  if (!p) return iso;
  const h12 = p.h % 12 === 0 ? 12 : p.h % 12;
  return `${h12}:${String(p.mi).padStart(2, '0')} ${p.h < 12 ? 'AM' : 'PM'}`;
}

export function fmtDay(iso: string, index: number): string {
  if (index === 0) return 'Today';
  if (index === 1) return 'Tomorrow';
  const p = parts(iso);
  if (!p) return iso;
  return new Date(p.y, p.mo - 1, p.d).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' });
}

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return DASH;
  const p = parts(iso);
  if (!p) return iso;
  return `${new Date(p.y, p.mo - 1, p.d).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}, ${fmtTime(iso)}`;
}
