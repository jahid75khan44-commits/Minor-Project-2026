import React, { useState } from 'react';
import { CloudSun, Eye, EyeOff, Lock, Mail, User } from 'lucide-react';
import {
  completePasswordResetApi,
  loginAuth,
  requestPasswordResetApi,
  signupAuth,
} from '../../services/api';

interface AuthScreenProps {
  onAuthenticated: (token: string) => void;
}

export const AuthScreen: React.FC<AuthScreenProps> = ({ onAuthenticated }) => {
  const resetToken = new URLSearchParams(window.location.search).get('reset_token') || '';
  const [mode, setMode] = useState<'login' | 'signup' | 'forgot' | 'reset'>(
    resetToken ? 'reset' : 'login'
  );
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError('');
    setSuccess('');
    setBusy(true);
    try {
      if (mode === 'forgot') {
        const response = await requestPasswordResetApi(email);
        setSuccess(response.message);
      } else if (mode === 'reset') {
        if (password !== confirmPassword) {
          setError('Passwords do not match.');
          return;
        }
        const response = await completePasswordResetApi({
          token: resetToken,
          password,
          confirm_password: confirmPassword,
        });
        window.history.replaceState({}, '', window.location.pathname);
        setPassword('');
        setConfirmPassword('');
        setMode('login');
        setSuccess(response.message);
      } else {
        const response = mode === 'signup'
          ? await signupAuth({ name, email, password, confirm_password: confirmPassword })
          : await loginAuth({ email, password });
        onAuthenticated(response.access_token);
      }
    } catch (err: any) {
      setError(err?.message || 'The request could not be completed.');
    } finally {
      setBusy(false);
    }
  };

  const changeMode = (nextMode: 'login' | 'signup' | 'forgot') => {
    setMode(nextMode);
    setError('');
    setSuccess('');
    setPassword('');
    setConfirmPassword('');
  };

  const title = mode === 'signup'
    ? 'Create your account'
    : mode === 'forgot'
      ? 'Reset your password'
      : mode === 'reset'
        ? 'Choose a new password'
        : 'Welcome back';

  return (
    <main className="min-h-screen bg-slate-950 text-white flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-3xl border border-slate-800 bg-slate-900 p-7 shadow-2xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-12 h-12 rounded-2xl bg-saffron-500 flex items-center justify-center">
            <CloudSun className="w-7 h-7 text-slate-950" />
          </div>
          <div>
            <h1 className="text-2xl font-black">Weather<span className="text-saffron-500">GPT</span></h1>
            <p className="text-xs text-slate-400">India Weather Intelligence</p>
          </div>
        </div>

        <h2 className="text-xl font-bold mb-5">{title}</h2>
        {(mode === 'login' || mode === 'signup') && (
          <div className="flex bg-slate-800 rounded-xl p-1 mb-5">
            {(['login', 'signup'] as const).map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => changeMode(item)}
                className={`flex-1 py-2 rounded-lg text-sm font-bold ${mode === item ? 'bg-saffron-500 text-white' : 'text-slate-400'}`}
              >
                {item === 'login' ? 'Login' : 'Sign Up'}
              </button>
            ))}
          </div>
        )}

        <form onSubmit={submit} className="space-y-4">
          {mode === 'signup' && (
            <label className="block">
              <span className="text-xs text-slate-400">Name</span>
              <div className="relative mt-1">
                <User className="w-4 h-4 absolute left-3 top-3 text-slate-500" />
                <input value={name} onChange={(e) => setName(e.target.value)} required minLength={2}
                  className="w-full rounded-xl bg-slate-950 border border-slate-700 pl-10 pr-3 py-2.5 text-sm" />
              </div>
            </label>
          )}
          {mode !== 'reset' && (
            <label className="block">
              <span className="text-xs text-slate-400">Email</span>
              <div className="relative mt-1">
                <Mail className="w-4 h-4 absolute left-3 top-3 text-slate-500" />
                <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required
                  autoComplete="email"
                  className="w-full rounded-xl bg-slate-950 border border-slate-700 pl-10 pr-3 py-2.5 text-sm" />
              </div>
            </label>
          )}
          {(mode === 'login' || mode === 'signup' || mode === 'reset') && (
            <label className="block">
              <span className="text-xs text-slate-400">{mode === 'reset' ? 'New password' : 'Password'}</span>
              <div className="relative mt-1">
                <Lock className="w-4 h-4 absolute left-3 top-3 text-slate-500" />
                <input type={showPassword ? 'text' : 'password'} value={password}
                  onChange={(e) => setPassword(e.target.value)} required minLength={8} maxLength={128}
                  autoComplete={mode === 'reset' ? 'new-password' : mode === 'signup' ? 'new-password' : 'current-password'}
                  className="w-full rounded-xl bg-slate-950 border border-slate-700 pl-10 pr-10 py-2.5 text-sm" />
                <button type="button" onClick={() => setShowPassword((shown) => !shown)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-3 top-2.5 text-slate-400 hover:text-white">
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </label>
          )}
          {(mode === 'signup' || mode === 'reset') && (
            <label className="block">
              <span className="text-xs text-slate-400">Confirm Password</span>
              <div className="relative mt-1">
                <input type={showConfirmPassword ? 'text' : 'password'} value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)} required minLength={8} maxLength={128}
                  autoComplete="new-password"
                  className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3 pr-10 py-2.5 text-sm" />
                <button type="button" onClick={() => setShowConfirmPassword((shown) => !shown)}
                  aria-label={showConfirmPassword ? 'Hide confirmation password' : 'Show confirmation password'}
                  className="absolute right-3 top-2.5 text-slate-400 hover:text-white">
                  {showConfirmPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </label>
          )}
          {success && <p role="status" className="text-sm text-emerald-400">{success}</p>}
          {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
          <button disabled={busy} className="w-full rounded-xl bg-saffron-500 hover:bg-saffron-600 disabled:opacity-60 py-3 font-bold">
            {busy
              ? 'Please wait…'
              : mode === 'login'
                ? 'Login'
                : mode === 'signup'
                  ? 'Create Account'
                  : mode === 'forgot'
                    ? 'Send reset instructions'
                    : 'Reset password'}
          </button>
        </form>

        {mode === 'login' && (
          <button type="button" onClick={() => changeMode('forgot')}
            className="mt-4 text-sm text-saffron-400 hover:text-saffron-300">
            Forgot Password?
          </button>
        )}
        {(mode === 'forgot' || mode === 'reset') && (
          <button type="button" onClick={() => changeMode('login')}
            className="mt-4 text-sm text-saffron-400 hover:text-saffron-300">
            Back to Login
          </button>
        )}
      </div>
    </main>
  );
};
