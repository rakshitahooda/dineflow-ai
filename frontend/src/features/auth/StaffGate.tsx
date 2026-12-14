import { useCallback, useEffect, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import { LockKeyhole, LogOut, RefreshCw, ShieldCheck } from 'lucide-react';
import { apiClient } from '../../services/apiClient';

type Session = { configured: boolean; authenticated: boolean; session_hours: number };
export function StaffGate({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const refresh = useCallback(async () => {
    try { setSession(await apiClient.get<Session>('/api/auth/session')); setError(''); }
    catch { setSession(null); setError('Could not check staff access. Check the local backend, then retry.'); }
  }, []);
  useEffect(() => {
    setSession(null); void refresh();
    const expired = () => { setSession(s => s ? { ...s, authenticated: false } : null); setPassword(''); setError('Your staff session ended. Sign in again.'); };
    const focus = () => { void refresh(); };
    window.addEventListener('dineflow-session-expired', expired);
    window.addEventListener('focus', focus);
    const timer = window.setInterval(focus, 30000);
    return () => { window.removeEventListener('dineflow-session-expired', expired); window.removeEventListener('focus', focus); window.clearInterval(timer); };
  }, [refresh]);
  async function login(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError('');
    try { await apiClient.post('/api/auth/login', { password }); setPassword(''); await refresh(); }
    catch (err) { setPassword(''); setError(err instanceof Error ? err.message : 'Sign-in failed.'); }
    finally { setBusy(false); }
  }
  async function logout() {
    setBusy(true); setError('');
    try { await apiClient.post('/api/auth/logout'); setSession(s => s ? { ...s, authenticated: false } : null); }
    catch { setError('Sign-out did not finish. Retry, or stop the backend to end all staff sessions.'); }
    finally { setBusy(false); }
  }
  if (session?.authenticated) return <>
    <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
      <span className="inline-flex items-center gap-2"><ShieldCheck className="h-4 w-4" /> Staff session · expires after eight hours or backend restart</span>
      <button disabled={busy} onClick={() => void logout()} className="inline-flex items-center gap-2 rounded-lg border border-emerald-300 px-3 py-1.5 font-semibold disabled:opacity-50"><LogOut className="h-4 w-4" /> Sign out</button>
    </div>
    {error && <p role="alert" className="mb-4 text-sm text-rose-700">{error}</p>}{children}
  </>;
  return <section className="mx-auto my-8 max-w-lg overflow-hidden rounded-3xl border border-brand-border bg-white shadow-sm">
    <div className="bg-brand-plum p-7 text-white"><LockKeyhole className="mb-4 h-8 w-8 text-brand-gold" /><p className="text-xs font-bold uppercase tracking-widest text-brand-gold">DineFlow / staff workspace</p><h1 className="mt-2 text-3xl font-bold">A private space for service.</h1><p className="mt-3 text-sm text-white/80">Kitchen, inventory, operations and admin share one local staff sign-in. Customer ordering stays open.</p></div>
    <div className="space-y-5 p-7">
      {!session && !error && <p role="status">Checking staff access…</p>}
      {session && !session.configured && <div className="space-y-3"><h2 className="font-semibold">Set your staff password on this PC</h2><p className="text-sm text-brand-muted">Stop the backend. In your activated Python environment, from the backend folder, run:</p><code className="block break-all rounded-lg bg-brand-cream p-3 text-sm">python -m app.core.setup_staff</code><p className="text-sm text-brand-muted">Enter a password privately in the terminal, then restart the backend and retry here. No default password is provided.</p></div>}
      {session?.configured && <form onSubmit={event => void login(event)} className="space-y-4"><label className="block text-sm font-semibold" htmlFor="staff-password">Staff password</label><input id="staff-password" type="password" autoComplete="current-password" maxLength={256} required value={password} onChange={event => setPassword(event.target.value)} className="w-full rounded-xl border border-brand-border px-4 py-3 focus:outline-none focus:ring-2 focus:ring-brand-gold" /><button disabled={busy} className="w-full rounded-xl bg-brand-plum px-4 py-3 font-semibold text-white disabled:opacity-50">{busy ? 'Signing in…' : 'Sign in to staff workspace'}</button></form>}
      {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
      {(!session || !session.configured) && <button onClick={() => void refresh()} className="inline-flex items-center gap-2 text-sm font-semibold"><RefreshCw className="h-4 w-4" /> Retry access check</button>}
      <p className="text-xs leading-relaxed text-brand-muted">Local prototype only. Keep the servers bound to 127.0.0.1. This shared staff password is not multi-user role management.</p>
    </div>
  </section>;
}
