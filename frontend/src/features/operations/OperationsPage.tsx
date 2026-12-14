import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, BrainCircuit, RefreshCw, ShieldCheck, Sparkles, Clock3 } from 'lucide-react';
import { apiClient } from '../../services/apiClient';

type Brief = {
  generated_at: string; day_utc: string; wait_minutes: number; active_orders: number; today_orders: number;
  today_marked_paid_paise: number; overdue_count: number; unknown_age_count: number; inventory_count: number;
  stock_alert_count: number; counts: Record<string, number>;
  overdue: { id: number; order_number: string; status: string; age_minutes: number }[];
  stock_alerts: { id: number; name: string; quantity: string; unit: string; reorder_level: string; status: string }[];
};
type Reply = { topic: string; mode: string; answer: string; snapshot: Brief };
const prompts = ['Give me an operations overview', 'Which kitchen tickets are waiting?', 'Which ingredients need restocking?', 'What are today’s marked paid totals?', 'Which dishes are most popular?', 'Show recorded waste'];
const message = (e: unknown) => e instanceof Error ? e.message : 'Could not reach the local backend.';

export const OperationsPage: React.FC = () => {
  const [brief, setBrief] = useState<Brief | null>(null);
  const [reply, setReply] = useState<Reply | null>(null);
  const [question, setQuestion] = useState('');
  const [useAI, setUseAI] = useState(false);
  const [waitMinutes, setWaitMinutes] = useState(15);
  const [loading, setLoading] = useState(false);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState('');
  const [askError, setAskError] = useState('');
  const seq = useRef(0);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; seq.current++; }; }, []);
  const refresh = useCallback(async () => {
    const current = ++seq.current;
    setLoading(true);
    try {
      const result = await apiClient.get<Brief>(`/api/operations/brief?wait_minutes=${waitMinutes}`);
      if (alive.current && seq.current === current) { setBrief(result); setError(''); }
    } catch (e) { if (alive.current && seq.current === current) setError(message(e)); }
    finally { if (alive.current && seq.current === current) setLoading(false); }
  }, [waitMinutes]);
  useEffect(() => { void refresh(); }, [refresh]);
  const ask = async (text: string) => {
    if (asking || !text.trim()) return;
    setQuestion(text); setAsking(true); setAskError(''); setReply(null);
    try {
      const result = await apiClient.post<Reply>('/api/operations/ask', { message: text.trim(), use_ai: useAI, wait_minutes: waitMinutes });
      if (alive.current) setReply(result);
    } catch (e) { if (alive.current) setAskError(message(e)); }
    finally { if (alive.current) setAsking(false); }
  };
  const time = (v: string) => new Date(v).toLocaleTimeString();
  return <div className="space-y-6 pb-8">
    <section className="bg-brand-plum text-brand-cream rounded-3xl p-6 sm:p-7 relative overflow-hidden">
      <div className="absolute right-0 top-0 w-48 h-48 rounded-full bg-brand-gold/10 -translate-y-16 translate-x-16" />
      <div className="flex items-center gap-2 text-brand-gold text-xs uppercase tracking-[.2em] font-semibold"><BrainCircuit className="w-4 h-4" /> DineFlow / operations</div>
      <h1 className="mt-3 text-2xl sm:text-3xl font-bold tracking-tight">Your shift, in focus.</h1>
      <p className="mt-3 max-w-xl text-brand-cream/75 text-sm leading-relaxed">A read-only assistant grounded in your local records. Find waiting tickets, stock flags and the next thing worth reviewing.</p>
      <div className="mt-5 flex items-center gap-2 text-xs text-brand-gold-light"><ShieldCheck className="w-4 h-4" /> No record changes. No purchases. No cloud AI calls.</div>
    </section>
    <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">Staff sign-in is required for this page. Your session lasts eight hours. Keep both servers on localhost; this is not a public deployment.</div>
    <div className="flex flex-wrap justify-between gap-3 items-center">
      <div className="text-sm text-brand-muted">{brief ? <>Brief captured {time(brief.generated_at)} · manual refresh</> : 'Load a fresh local brief to begin.'}</div>
      <div className="flex flex-wrap items-center gap-3">
        <label className="text-sm text-brand-muted">Flag tickets after <select aria-label="Waiting time flag" value={waitMinutes} disabled={asking} onChange={e => setWaitMinutes(Number(e.target.value))} className="ml-2 bg-white border border-brand-border rounded-lg px-2 py-2 text-brand-plum"><option value={5}>5 minutes</option><option value={15}>15 minutes</option><option value={30}>30 minutes</option><option value={60}>60 minutes</option></select></label>
        <button onClick={() => void refresh()} disabled={loading} className="flex items-center gap-2 px-3 py-2 bg-white border border-brand-border rounded-lg text-sm disabled:opacity-50"><RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />Refresh brief</button>
      </div>
    </div>
    {error && <p role="alert" className="rounded-xl bg-rose-50 text-rose-800 p-4 text-sm">{error} {brief ? 'The displayed brief is out of date. Refresh after reconnecting.' : 'Start your backend and try Refresh brief.'}</p>}
    {brief && <>
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-3" aria-label="Operations metrics">
        {[
          ['Active kitchen', brief.active_orders, 'Pending, preparing or ready'],
          ['Waiting flags', brief.overdue_count, `Placed ${brief.wait_minutes}+ minutes ago`],
          ['Reorder flags', brief.stock_alert_count, brief.inventory_count ? `${brief.inventory_count} measured ingredients` : 'Inventory not entered yet'],
          ['Orders created today', brief.today_orders, `${brief.day_utc} · UTC day`],
        ].map(([label, value, note]) => <div key={label} className="bg-white rounded-2xl border border-brand-border p-4 sm:p-5"><p className="text-xs text-brand-muted uppercase tracking-wide">{label}</p><p className="mt-2 text-3xl font-bold text-brand-plum">{value}</p><p className="mt-2 text-xs text-brand-muted">{note}</p></div>)}
      </section>
      <div className="grid lg:grid-cols-2 gap-5">
        <section className="bg-white rounded-2xl border border-brand-border p-5">
          <div className="flex justify-between gap-3 items-center"><h2 className="font-semibold text-lg">Review the queue</h2><Link to="/kitchen" className="text-xs flex gap-1 items-center text-brand-muted">Kitchen <ArrowRight className="w-3 h-3" /></Link></div>
          <p className="text-xs text-brand-muted mt-2">Elapsed since order placement, not an AI cooking-time estimate.</p>
          <ul className="mt-4 space-y-2">{brief.overdue.map(o => <li key={o.id} className="bg-brand-cream rounded-xl px-3 py-3 flex justify-between gap-3"><div className="min-w-0"><p className="font-medium text-sm break-all">{o.order_number}</p><p className="text-xs text-brand-muted mt-1">{o.status}</p></div><span className="shrink-0 text-xs text-amber-800 flex items-center gap-1"><Clock3 className="w-3 h-3" />{o.age_minutes} min</span></li>)}</ul>
          {!brief.overdue.length && <p className="py-5 text-sm text-brand-muted">No active tickets cross this waiting threshold.</p>}
          {brief.overdue_count > 10 && <p className="text-xs mt-3">Showing the 10 oldest of {brief.overdue_count} flagged tickets.</p>}
          {!!brief.unknown_age_count && <p className="text-xs mt-3 text-amber-800">{brief.unknown_age_count} active tickets could not be aged reliably.</p>}
        </section>
        <section className="bg-white rounded-2xl border border-brand-border p-5">
          <div className="flex justify-between gap-3 items-center"><h2 className="font-semibold text-lg">Stock watch</h2><Link to="/inventory" className="text-xs flex gap-1 items-center text-brand-muted">Inventory <ArrowRight className="w-3 h-3" /></Link></div>
          <p className="text-xs text-brand-muted mt-2">Manual balances only; orders do not deduct ingredients.</p>
          <ul className="mt-4 space-y-2">{brief.stock_alerts.map(i => <li key={i.id} className="bg-brand-cream rounded-xl px-3 py-3 flex justify-between gap-3"><div className="min-w-0"><p className="font-medium text-sm break-words">{i.name}</p><p className="text-xs text-brand-muted mt-1">Reorder level {i.reorder_level} {i.unit}</p></div><span className="text-xs text-amber-800 shrink-0">{i.quantity} {i.unit} left</span></li>)}</ul>
          {!brief.stock_alerts.length && <p className="py-5 text-sm text-brand-muted">{brief.inventory_count ? 'No recorded balances are at or below their reorder levels.' : 'Add measured ingredients in Inventory to enable stock watch.'}</p>}
          {brief.stock_alert_count > 10 && <p className="text-xs mt-3">Showing 10 of {brief.stock_alert_count} flagged ingredients.</p>}
        </section>
      </div>
    </>}
    <section className="bg-white rounded-2xl border border-brand-border p-5 sm:p-7">
      <h2 className="font-semibold text-xl flex items-center gap-2"><Sparkles className="w-5 h-5 text-brand-gold-dark" /> Ask your operations assistant</h2>
      <p className="text-sm text-brand-muted mt-2">Answers use a fresh database snapshot. This assistant cannot change records or make forecasts.</p>
      <div className="flex flex-wrap gap-2 mt-5">{prompts.map(p => <button key={p} disabled={asking} onClick={() => void ask(p)} className="text-xs px-3 py-2 border border-brand-border rounded-full hover:bg-brand-cream disabled:opacity-50">{p}</button>)}</div>
      <form className="mt-5" onSubmit={e => { e.preventDefault(); void ask(question); }}>
        <label htmlFor="operations-question" className="text-sm font-medium">Your question</label>
        <div className="flex flex-col sm:flex-row gap-2 mt-2"><input id="operations-question" value={question} maxLength={500} disabled={asking} onChange={e => setQuestion(e.target.value)} placeholder="What needs my attention right now?" className="min-w-0 flex-1 rounded-xl border border-brand-border px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-brand-gold" /><button type="submit" disabled={asking || !question.trim()} className="bg-brand-plum text-brand-cream px-5 py-3 rounded-xl text-sm font-medium disabled:opacity-50">{asking ? 'Reading records…' : 'Ask assistant'}</button></div>
        <label className="mt-4 flex gap-2 items-start text-xs text-brand-muted"><input type="checkbox" checked={useAI} disabled={asking} onChange={e => setUseAI(e.target.checked)} className="mt-0.5" /><span>Use local Ollama for unfamiliar phrasing (optional). Only your question is sent to the configured loopback model. AI selects a topic; all facts and answers are computed by code.</span></label>
      </form>
      {askError && <p role="alert" className="mt-4 p-3 rounded-lg bg-rose-50 text-rose-800 text-sm">{askError} Try again after reconnecting.</p>}
      <div aria-live="polite">{reply && <article className="mt-5 bg-brand-cream rounded-xl p-4 sm:p-5"><div className="flex flex-wrap gap-2 items-center justify-between text-xs text-brand-muted mb-3"><span>{reply.mode === 'ollama_router' ? 'Local AI topic routing · computed facts' : reply.mode === 'rules_fallback' ? 'Local AI unavailable · rules fallback' : 'Rules-based · computed facts'}</span><span>Answer snapshot {time(reply.snapshot.generated_at)}</span></div><p className="whitespace-pre-wrap text-sm leading-relaxed break-words">{reply.answer}</p></article>}</div>
    </section>
  </div>;
};
