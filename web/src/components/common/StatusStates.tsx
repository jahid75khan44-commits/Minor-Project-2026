import React from 'react';
import { AlertTriangle, Inbox, RefreshCw } from 'lucide-react';

export const LoadingCard: React.FC<{ label?: string; lines?: number }> = ({ label = 'Loading…', lines = 3 }) => (
  <div role="status" aria-live="polite" className="glass-panel rounded-3xl p-6 border border-slate-200 dark:border-slate-800 animate-pulse space-y-3">
    <span className="sr-only">{label}</span>
    {Array.from({ length: lines }).map((_, i) => (
      <div key={i} className="h-5 rounded bg-slate-200 dark:bg-slate-800" style={{ width: `${90 - i * 18}%` }} />
    ))}
  </div>
);

export const ErrorCard: React.FC<{ title?: string; message: string; onRetry?: () => void }> = ({
  title = 'Something went wrong', message, onRetry,
}) => (
  <div role="alert" className="rounded-3xl p-6 border border-red-300 dark:border-red-500/50 bg-red-50 dark:bg-red-950/40 text-red-800 dark:text-red-200 flex items-start gap-3">
    <AlertTriangle className="w-5 h-5 mt-0.5 shrink-0" aria-hidden="true" />
    <div className="flex-1 text-sm">
      <p className="font-bold">{title}</p>
      <p className="mt-1">{message}</p>
      {onRetry && (
        <button onClick={onRetry} className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-xl border border-red-400/60 hover:bg-red-100 dark:hover:bg-red-900/40">
          <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" /> Try again
        </button>
      )}
    </div>
  </div>
);

export const EmptyState: React.FC<{ title: string; message?: string; children?: React.ReactNode }> = ({ title, message, children }) => (
  <div className="rounded-3xl p-8 border border-dashed border-slate-300 dark:border-slate-700 text-center text-slate-600 dark:text-slate-400">
    <Inbox className="w-8 h-8 mx-auto mb-2 opacity-60" aria-hidden="true" />
    <p className="font-semibold text-slate-800 dark:text-slate-200">{title}</p>
    {message && <p className="text-sm mt-1">{message}</p>}
    {children}
  </div>
);
