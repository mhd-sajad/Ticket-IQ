/* ──────────────────────────────────────────
   Review Queue Page – VOID-Inspired Heart Disease Design System
   ────────────────────────────────────────── */
import { useEffect, useState } from 'react';
import { fetchReviewQueue, triggerRetrain } from '../lib/api';
import { cn, pct, formatDateTime, CATEGORY_COLORS, URGENCY_COLORS } from '../lib/utils';
import { Card, Badge, PageHeader, LoadingState, ErrorState, EmptyState, Spinner } from '../components/ui';
import type { ReviewItem, RetrainResult } from '../types';

/* ═══════════════════════════════════════════
   REVIEW QUEUE PAGE — VOID DESIGN SYSTEM
   ═══════════════════════════════════════════ */
export default function ReviewQueuePage() {
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [retraining, setRetraining] = useState(false);
  const [retrainError, setRetrainError] = useState<string | null>(null);
  const [adminToken, setAdminToken] = useState('');
  const [retrainResult, setRetrainResult] = useState<RetrainResult | null>(null);
  const [filter, setFilter] = useState<'all' | 'pending' | 'used_for_retraining'>('all');

  useEffect(() => {
    fetchReviewQueue()
      .then(setItems)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const handleRetrain = async () => {
    setRetraining(true);
    setRetrainResult(null);
    setRetrainError(null);
    try {
      const result = await triggerRetrain(adminToken.trim());
      setRetrainResult(result);
      fetchReviewQueue().then(setItems);
    } catch (e: unknown) {
      setRetrainError(e instanceof Error ? e.message : 'Retraining failed.');
    } finally {
      setRetraining(false);
    }
  };

  const accepted = retrainResult?.status === 'completed';
  const f1Change = retrainResult ? (retrainResult.f1_after - retrainResult.f1_before) * 100 : 0;

  const filtered = filter === 'all' ? items : items.filter(i => i.status === filter);

  if (loading) return <LoadingState label="FETCHING ACTIVE AUDIT QUEUE…" />;
  if (error && !items.length) return <ErrorState message={error} />;

  return (
    <div className="max-w-7xl mx-auto space-y-8 pb-12">
      <PageHeader
        eyebrow="HUMAN-IN-THE-LOOP"
        title="REVIEW QUEUE & ACTIVE RETRAINING ENGINE"
        description="Ambiguous low-confidence tickets (&lt; 50% Category or &lt; 45% Urgency) and agent-corrected records."
      />

      {/* Controls */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          {(['all', 'pending', 'used_for_retraining'] as const).map(f => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={cn(
                'pill-tag !py-1.5 !px-3.5 transition-all cursor-pointer',
                filter === f
                  ? '!border-[#d4f53c] !text-[#d4f53c] !bg-[#111111] shadow-[0_0_10px_rgba(212,245,60,0.15)]'
                  : 'hover:text-white',
              )}
            >
              <span className={cn('dot', filter !== f && '!bg-[#555555] !shadow-none')} />
              <span>{f === 'all' ? 'ALL QUEUE' : f === 'pending' ? 'PENDING' : 'RETRAINED'}</span>
              <span className="ml-1 text-[10px] font-bold text-white">
                ({f === 'all' ? items.length : items.filter(i => i.status === f).length})
              </span>
            </button>
          ))}
        </div>

        <form
          className="flex flex-wrap items-center gap-3"
          onSubmit={e => {
            e.preventDefault();
            handleRetrain();
          }}
        >
        <input
          type="password"
          value={adminToken}
          onChange={e => setAdminToken(e.target.value)}
          placeholder="Admin token"
          aria-label="Admin token for retraining"
          autoComplete="off"
          className="rounded-xl border border-[#1a1a1a] bg-[#000000] px-3.5 py-2 font-mono text-xs text-white placeholder:text-[#888888] focus:outline-none focus:border-[#d4f53c]"
        />
        <button
          type="submit"
          disabled={retraining}
          className="btn-lime !text-xs !py-2.5 !px-5"
        >
          {retraining ? (
            <>
              <Spinner size="sm" />
              RETRAINING ON ACCUMULATED DATA…
            </>
          ) : (
            <>
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
              RETRAIN MODEL (ADMIN) →
            </>
          )}
        </button>
        </form>
      </div>

      {/* Retrain refused or failed */}
      {retrainError && (
        <Card className="p-5 border-l-4 border-l-[#ff8c42] bg-[#ff8c42]/5">
          <p role="alert" className="font-body text-sm text-white">{retrainError}</p>
          <p className="font-body text-xs text-[#888888] mt-1">
            Retraining changes the live model, so only the site admin can run it. The model was not changed.
          </p>
        </Card>
      )}

      {/* Retrain result */}
      {retrainResult && (
        <Card
          className={cn(
            'p-6 border-l-4',
            accepted ? 'border-l-[#d4f53c] bg-[#d4f53c]/5' : 'border-l-[#ff8c42] bg-[#ff8c42]/5',
          )}
        >
          <p role="status" className="font-display text-2xl uppercase tracking-wider text-white">
            {accepted ? 'NEW MODEL IS LIVE' : 'NEW MODEL REJECTED'}
          </p>
          <p className="font-body text-sm text-[#888888] mt-1">{retrainResult.message}</p>
          <p className="font-mono text-xs text-[#888888] mt-2">
            MACRO F1 ON VALIDATION DATA: <span className="text-white">{pct(retrainResult.f1_before)}</span>
            <span className="mx-2 text-[#555555]">→</span>
            <span className="text-white">{pct(retrainResult.f1_after)}</span>
            <span className="ml-2">
              ({f1Change >= 0 ? '+' : ''}{f1Change.toFixed(1)} pp)
            </span>
          </p>
        </Card>
      )}

      {/* Table */}
      {filtered.length === 0 ? (
        <EmptyState title="NO ITEMS IN SELECTED FILTER" description="All tickets have been reviewed or none match the active filter criteria." />
      ) : (
        <Card className="overflow-hidden p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-left" role="table">
              <thead>
                <tr className="border-b border-[#1a1a1a] bg-[#050505]">
                  <th className="px-5 py-4 font-mono text-[10px] uppercase tracking-widest text-[#888888]">TICKET CONTENT</th>
                  <th className="px-5 py-4 font-mono text-[10px] uppercase tracking-widest text-[#888888]">PREDICTED</th>
                  <th className="px-5 py-4 font-mono text-[10px] uppercase tracking-widest text-[#888888]">HUMAN REVISION</th>
                  <th className="px-5 py-4 font-mono text-[10px] uppercase tracking-widest text-[#888888]">CONFIDENCE</th>
                  <th className="px-5 py-4 font-mono text-[10px] uppercase tracking-widest text-[#888888]">STATUS</th>
                  <th className="px-5 py-4 font-mono text-[10px] uppercase tracking-widest text-[#888888]">TIMESTAMP</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1a1a1a]/60">
                {filtered.map(item => (
                  <tr key={item.id} className="hover:bg-[#111111]/40 transition-colors">
                    <td className="px-5 py-4 max-w-sm">
                      <p className="font-body text-xs text-[#ffffff] line-clamp-2">{item.text}</p>
                    </td>
                    <td className="px-5 py-4 whitespace-nowrap">
                      <div className="space-y-1">
                        <Badge color={CATEGORY_COLORS[item.predicted_category]}>{item.predicted_category}</Badge>
                        <div>
                          <Badge color={URGENCY_COLORS[item.predicted_urgency]}>{item.predicted_urgency}</Badge>
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-4 whitespace-nowrap">
                      {item.corrected_category ? (
                        <div className="space-y-1">
                          <Badge color={CATEGORY_COLORS[item.corrected_category]}>{item.corrected_category}</Badge>
                          {item.corrected_urgency && (
                            <div>
                              <Badge color={URGENCY_COLORS[item.corrected_urgency]}>{item.corrected_urgency}</Badge>
                            </div>
                          )}
                        </div>
                      ) : (
                        <span className="font-mono text-xs text-[#555555]">—</span>
                      )}
                    </td>
                    <td className="px-5 py-4 whitespace-nowrap">
                      <span className={cn(
                        'font-mono text-xs font-bold',
                        item.confidence < 0.5 ? 'text-[#ff4444]' : 'text-[#ff8c42]',
                      )}>
                        {pct(item.confidence, 0)}
                      </span>
                    </td>
                    <td className="px-5 py-4 whitespace-nowrap">
                      <Badge
                        color={item.status === 'pending' ? '#ff8c42' : '#d4f53c'}
                      >
                        {item.status === 'used_for_retraining' ? 'RETRAINED' : item.status.toUpperCase()}
                      </Badge>
                    </td>
                    <td className="px-5 py-4 whitespace-nowrap font-mono text-[11px] text-[#555555]">
                      {formatDateTime(item.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
