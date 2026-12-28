import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  History,
  Pencil,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trash2,
  XCircle,
} from 'lucide-react';
import { formatApiErrorMessage } from '@/api/errors';
import { decimalStringToMinor } from '@/api/mappers';
import { optimisationApi } from '@/api/optimisation.api';
import type {
  ActionHistoryResponse,
  ActionPlanResponse,
  MetricComparison,
  OutcomeVerificationResponse,
  RecommendationEffectivenessResponse,
  RecommendationResponse,
} from '@/api/types';
import { Dialog } from '@/components/shared/Dialog';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/shared/Tabs';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { formatCurrency, formatShortDate } from '@/lib/currency';
import type { CurrencyCode, FinancialStatusTone } from '@/types/financial';

const PRIORITY_TONE: Record<string, FinancialStatusTone> = {
  high: 'negative',
  medium: 'warning',
  low: 'neutral',
};

const APPROVAL_TONE: Record<string, FinancialStatusTone> = {
  pending_approval: 'warning',
  approved: 'positive',
  rejected: 'negative',
  cancelled: 'neutral',
};

const EXECUTION_TONE: Record<string, FinancialStatusTone> = {
  proposed: 'neutral',
  in_progress: 'accent',
  completed: 'positive',
  failed: 'negative',
  cancelled: 'neutral',
};

const VERIFICATION_TONE: Record<string, FinancialStatusTone> = {
  achieved: 'positive',
  partially_achieved: 'warning',
  not_achieved: 'negative',
  insufficient_data: 'neutral',
};

const TASK_STATUSES = ['pending', 'in_progress', 'completed', 'skipped'] as const;

function displayStatus(value: string): string {
  return value.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

function humanizeKey(key: string): string {
  return key
    .replace(/_/g, ' ')
    .replace(/\bpct\b/g, '%')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function isMoneyKey(key: string): boolean {
  return /(amount|savings|income|expense|cash|balance|emi|outstanding|impact|interest|principal|investment|target|shortfall|spending|headroom|requirement|cost|budget)/i.test(
    key,
  );
}

function formatFigureValue(key: string, value: unknown, currency: CurrencyCode): string {
  if (value === null || value === undefined) return '—';
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (typeof value === 'number') {
    if (/pct|percent|_(rate|ratio)(_|$)/i.test(key)) {
      return `${value.toLocaleString('en-IN', { maximumFractionDigits: 2 })}%`;
    }
    if (isMoneyKey(key)) {
      return formatCurrency(Math.round(value * 100), currency);
    }
    return value.toLocaleString('en-IN', { maximumFractionDigits: 2 });
  }
  if (Array.isArray(value)) {
    if (!value.length) return '—';
    return value
      .map((v) => {
        if (v && typeof v === 'object') {
          const record = v as Record<string, unknown>;
          if ('category' in record && 'amount' in record) {
            return `${String(record.category)}: ${formatFigureValue('amount', record.amount, currency)}`;
          }
          if ('name' in record && 'outstanding' in record) {
            return `${String(record.name)}: ${formatFigureValue('outstanding', record.outstanding, currency)}`;
          }
          return JSON.stringify(v);
        }
        return String(v);
      })
      .join(', ');
  }
  if (value && typeof value === 'object') {
    const record = value as Record<string, unknown>;
    if ('attempts' in record && 'average_achievement_pct' in record) {
      return `${String(record.attempts)} attempt(s) · ${Number(record.average_achievement_pct).toFixed(1)}% avg`;
    }
    return JSON.stringify(value);
  }
  return String(value);
}

function toNumberOrNull(value: string): number | null {
  const trimmed = value.trim();
  if (!trimmed) return null;
  const parsed = Number(trimmed);
  return Number.isFinite(parsed) ? parsed : null;
}

function moneyOrDash(value: string | number | null | undefined, currency: CurrencyCode): string {
  if (value === null || value === undefined || value === '') return '—';
  const minor = typeof value === 'number' ? Math.round(value * 100) : decimalStringToMinor(value);
  return formatCurrency(minor, currency);
}

function dateInputValue(iso: string | null): string {
  if (!iso) return '';
  return iso.slice(0, 10);
}

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

function daysAgoIso(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

// ── Create plan dialog ───────────────────────────────────────────────────────

interface CreatePlanDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  recommendation: RecommendationResponse | null;
  currency: CurrencyCode;
  onCreated: (plan: ActionPlanResponse) => void;
}

function CreatePlanDialog({
  open,
  onOpenChange,
  recommendation,
  currency,
  onCreated,
}: CreatePlanDialogProps) {
  const [title, setTitle] = useState('');
  const [targetAmount, setTargetAmount] = useState('');
  const [monthlyContribution, setMonthlyContribution] = useState('');
  const [durationMonths, setDurationMonths] = useState('');
  const [targetDate, setTargetDate] = useState('');
  const [notes, setNotes] = useState('');
  const [taskDescription, setTaskDescription] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !recommendation) return;
    setTitle(recommendation.title);
    setTargetAmount(recommendation.suggested_target_amount ?? '');
    setMonthlyContribution(recommendation.suggested_monthly_contribution ?? '');
    setDurationMonths(
      recommendation.suggested_duration_months != null
        ? String(recommendation.suggested_duration_months)
        : '',
    );
    setTargetDate('');
    setNotes('');
    setTaskDescription(recommendation.suggested_action);
    setError(null);
  }, [open, recommendation]);

  const handleSubmit = async () => {
    if (!recommendation) return;
    setSubmitting(true);
    setError(null);
    try {
      const plan = await optimisationApi.createFromRecommendation({
        recommendation_id: recommendation.id,
        title: title.trim() || null,
        objective: recommendation.title,
        target_amount: toNumberOrNull(targetAmount),
        monthly_contribution: toNumberOrNull(monthlyContribution),
        duration_months: toNumberOrNull(durationMonths),
        target_date: targetDate || null,
        decision_notes: notes.trim() || null,
        tasks: taskDescription.trim()
          ? [{ task_description: taskDescription.trim() }]
          : [],
      });
      onCreated(plan);
      onOpenChange(false);
    } catch (err) {
      setError(formatApiErrorMessage(err, 'Unable to create action plan.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Create Action Plan"
      description={recommendation ? `From recommendation: ${recommendation.title}` : undefined}
      className="max-w-xl"
    >
      <div className="space-y-3 text-xs">
        {recommendation && (
          <div className="rounded-md border border-border bg-surface-subtle/50 p-3">
            <p className="font-semibold text-text-primary">{recommendation.title}</p>
            <p className="mt-1 text-text-secondary">{recommendation.reason}</p>
            <p className="mt-2 font-medium text-text-primary">
              Expected impact: {moneyOrDash(recommendation.expected_impact, currency)}
            </p>
          </div>
        )}
        <div>
          <label className="mb-1 block font-medium text-text-secondary">Plan title</label>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
          />
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block font-medium text-text-secondary">Target amount</label>
            <input
              type="number"
              min={0}
              value={targetAmount}
              onChange={(e) => setTargetAmount(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
          </div>
          <div>
            <label className="mb-1 block font-medium text-text-secondary">Monthly contribution</label>
            <input
              type="number"
              min={0}
              value={monthlyContribution}
              onChange={(e) => setMonthlyContribution(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
          </div>
          <div>
            <label className="mb-1 block font-medium text-text-secondary">Duration (months)</label>
            <input
              type="number"
              min={1}
              value={durationMonths}
              onChange={(e) => setDurationMonths(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
          </div>
          <div>
            <label className="mb-1 block font-medium text-text-secondary">Target date</label>
            <input
              type="date"
              value={targetDate}
              onChange={(e) => setTargetDate(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
          </div>
        </div>
        <div>
          <label className="mb-1 block font-medium text-text-secondary">First task</label>
          <input
            value={taskDescription}
            onChange={(e) => setTaskDescription(e.target.value)}
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
          />
        </div>
        <div>
          <label className="mb-1 block font-medium text-text-secondary">Decision notes (optional)</label>
          <textarea
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
          />
        </div>
        {error && <p className="text-negative">{error}</p>}
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="secondary" size="sm" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button variant="primary" size="sm" disabled={submitting} onClick={() => void handleSubmit()}>
            {submitting ? 'Creating…' : 'Create plan'}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}

// ── Edit plan dialog ─────────────────────────────────────────────────────────

interface EditPlanDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  plan: ActionPlanResponse | null;
  currency: CurrencyCode;
  onUpdated: (plan: ActionPlanResponse) => void;
}

function EditPlanDialog({ open, onOpenChange, plan, currency, onUpdated }: EditPlanDialogProps) {
  const [title, setTitle] = useState('');
  const [objective, setObjective] = useState('');
  const [targetAmount, setTargetAmount] = useState('');
  const [monthlyContribution, setMonthlyContribution] = useState('');
  const [durationMonths, setDurationMonths] = useState('');
  const [targetDate, setTargetDate] = useState('');
  const [decisionNotes, setDecisionNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !plan) return;
    setTitle(plan.title ?? '');
    setObjective(plan.objective);
    setTargetAmount(plan.target_amount ?? '');
    setMonthlyContribution(plan.monthly_contribution ?? '');
    setDurationMonths(plan.duration_months != null ? String(plan.duration_months) : '');
    setTargetDate(dateInputValue(plan.target_date));
    setDecisionNotes(plan.decision_notes ?? '');
    setError(null);
  }, [open, plan]);

  const handleSubmit = async () => {
    if (!plan) return;
    setSubmitting(true);
    setError(null);
    try {
      const payload: Parameters<typeof optimisationApi.updateActionPlan>[1] = {
        title: title.trim() || null,
        objective: objective.trim() || plan.objective,
        target_amount: toNumberOrNull(targetAmount),
        monthly_contribution: toNumberOrNull(monthlyContribution),
        duration_months: toNumberOrNull(durationMonths),
        target_date: targetDate || null,
        decision_notes: decisionNotes.trim() || null,
      };
      const updated = await optimisationApi.updateActionPlan(plan.id, payload);
      onUpdated(updated);
      onOpenChange(false);
    } catch (err) {
      setError(formatApiErrorMessage(err, 'Unable to update action plan.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Edit Action Plan"
      description="Adjust proposed amounts, deadlines, and decision notes."
      className="max-w-xl"
    >
      <div className="space-y-3 text-xs">
        <div>
          <label className="mb-1 block font-medium text-text-secondary">Plan title</label>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
          />
        </div>
        <div>
          <label className="mb-1 block font-medium text-text-secondary">Objective</label>
          <input
            value={objective}
            onChange={(e) => setObjective(e.target.value)}
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
          />
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block font-medium text-text-secondary">Target amount</label>
            <input
              type="number"
              min={0}
              value={targetAmount}
              onChange={(e) => setTargetAmount(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
            <p className="mt-0.5 text-[11px] text-text-secondary">
              Current: {moneyOrDash(plan?.target_amount, currency)}
            </p>
          </div>
          <div>
            <label className="mb-1 block font-medium text-text-secondary">Monthly contribution</label>
            <input
              type="number"
              min={0}
              value={monthlyContribution}
              onChange={(e) => setMonthlyContribution(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
            <p className="mt-0.5 text-[11px] text-text-secondary">
              Current: {moneyOrDash(plan?.monthly_contribution, currency)}
            </p>
          </div>
          <div>
            <label className="mb-1 block font-medium text-text-secondary">Duration (months)</label>
            <input
              type="number"
              min={1}
              value={durationMonths}
              onChange={(e) => setDurationMonths(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
          </div>
          <div>
            <label className="mb-1 block font-medium text-text-secondary">Target date</label>
            <input
              type="date"
              value={targetDate}
              onChange={(e) => setTargetDate(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
          </div>
        </div>
        <div>
          <label className="mb-1 block font-medium text-text-secondary">Decision notes</label>
          <textarea
            rows={3}
            value={decisionNotes}
            onChange={(e) => setDecisionNotes(e.target.value)}
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
          />
        </div>
        {error && <p className="text-negative">{error}</p>}
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="secondary" size="sm" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button variant="primary" size="sm" disabled={submitting} onClick={() => void handleSubmit()}>
            {submitting ? 'Saving…' : 'Save changes'}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}

// ── Decision dialog ──────────────────────────────────────────────────────────

interface DecisionDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  plan: ActionPlanResponse | null;
  decision: 'approved' | 'rejected' | 'cancelled' | null;
  onUpdated: (plan: ActionPlanResponse) => void;
}

function DecisionDialog({ open, onOpenChange, plan, decision, onUpdated }: DecisionDialogProps) {
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setNotes(plan?.decision_notes ?? '');
    setError(null);
  }, [open, plan]);

  if (!plan || !decision) return null;

  const title =
    decision === 'approved'
      ? 'Approve Action Plan'
      : decision === 'rejected'
        ? 'Reject Action Plan'
        : 'Cancel Action Plan';

  const handleSubmit = async () => {
    setSubmitting(true);
    setError(null);
    try {
      const updated = await optimisationApi.updateActionPlan(plan.id, {
        approval_status: decision,
        decision_notes: notes.trim() || null,
      });
      onUpdated(updated);
      onOpenChange(false);
    } catch (err) {
      setError(formatApiErrorMessage(err, 'Unable to record decision.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={title}
      description={`Record your decision for "${plan.title ?? plan.objective}". No bank transfer or automatic financial action is performed.`}
    >
      <div className="space-y-3 text-xs">
        <div>
          <label className="mb-1 block font-medium text-text-secondary">Decision notes</label>
          <textarea
            rows={3}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Reason for the decision (optional)"
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
          />
        </div>
        {error && <p className="text-negative">{error}</p>}
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="secondary" size="sm" onClick={() => onOpenChange(false)}>
            Back
          </Button>
          <Button
            variant={decision === 'approved' ? 'primary' : 'danger'}
            size="sm"
            disabled={submitting}
            onClick={() => void handleSubmit()}
          >
            {submitting ? 'Saving…' : displayStatus(decision)}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}

// ── Verify dialog ────────────────────────────────────────────────────────────

interface VerifyDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  plan: ActionPlanResponse | null;
  onVerified: (verification: OutcomeVerificationResponse) => void;
}

function VerifyDialog({ open, onOpenChange, plan, onVerified }: VerifyDialogProps) {
  const [periodStart, setPeriodStart] = useState(daysAgoIso(29));
  const [periodEnd, setPeriodEnd] = useState(todayIso());
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setPeriodStart(daysAgoIso(29));
    setPeriodEnd(todayIso());
    setNotes('');
    setError(null);
  }, [open]);

  if (!plan) return null;

  const handleSubmit = async () => {
    setSubmitting(true);
    setError(null);
    try {
      const result = await optimisationApi.verifyOutcome(plan.id, {
        verification_period_start: periodStart,
        verification_period_end: periodEnd,
        notes: notes.trim() || null,
      });
      onVerified(result);
      onOpenChange(false);
    } catch (err) {
      setError(formatApiErrorMessage(err, 'Unable to verify outcome.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Verify Outcome"
      description={`Compare expected results against actual recorded transactions for "${plan.title ?? plan.objective}".`}
    >
      <div className="space-y-3 text-xs">
        <p className="rounded-md border border-border bg-surface-subtle/50 p-3 text-text-secondary">
          Verification uses deterministic calculations from recorded transactions over the selected
          period. It reports observed changes, not proof of causation.
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block font-medium text-text-secondary">Period start</label>
            <input
              type="date"
              value={periodStart}
              max={todayIso()}
              onChange={(e) => setPeriodStart(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
          </div>
          <div>
            <label className="mb-1 block font-medium text-text-secondary">Period end</label>
            <input
              type="date"
              value={periodEnd}
              max={todayIso()}
              onChange={(e) => setPeriodEnd(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
          </div>
        </div>
        <div>
          <label className="mb-1 block font-medium text-text-secondary">Verification notes</label>
          <textarea
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
          />
        </div>
        {error && <p className="text-negative">{error}</p>}
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="secondary" size="sm" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button variant="primary" size="sm" disabled={submitting} onClick={() => void handleSubmit()}>
            {submitting ? 'Verifying…' : 'Run verification'}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}

// ── History dialog ───────────────────────────────────────────────────────────

interface HistoryDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  plan: ActionPlanResponse | null;
}

function HistoryDialog({ open, onOpenChange, plan }: HistoryDialogProps) {
  const [items, setItems] = useState<ActionHistoryResponse[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !plan) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    optimisationApi
      .listActionHistory(plan.id, { page: 1, page_size: 100 })
      .then((res) => {
        if (!cancelled) setItems(res.items);
      })
      .catch((err) => {
        if (!cancelled) setError(formatApiErrorMessage(err, 'Unable to load action history.'));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, plan]);

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Action History"
      description={plan ? plan.title ?? plan.objective : undefined}
      className="max-w-2xl"
    >
      {loading ? (
        <LoadingSkeleton className="h-40 w-full" />
      ) : error ? (
        <ErrorState title="History unavailable" description={error} />
      ) : items.length === 0 ? (
        <EmptyState title="No history yet" description="Changes to this plan will appear here." />
      ) : (
        <div className="max-h-[60vh] space-y-3 overflow-y-auto pr-1">
          {items.map((item) => (
            <div key={item.id} className="rounded-md border border-border p-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-text-primary">{displayStatus(item.event_type)}</span>
                <span className="text-[11px] text-text-secondary">
                  {new Date(item.created_at).toLocaleString('en-IN')}
                </span>
              </div>
              <p className="mt-1 text-text-secondary">{item.summary}</p>
            </div>
          ))}
        </div>
      )}
    </Dialog>
  );
}

// ── Recommendation card ──────────────────────────────────────────────────────

function RecommendationCard({
  rec,
  currency,
  onCreate,
}: {
  rec: RecommendationResponse;
  currency: CurrencyCode;
  onCreate: (rec: RecommendationResponse) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const figures = Object.entries(rec.supporting_figures || {});
  return (
    <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <FinancialStatusIndicator
              label={`${displayStatus(rec.priority)} priority`}
              tone={PRIORITY_TONE[rec.priority] ?? 'neutral'}
            />
            <FinancialStatusIndicator label={displayStatus(rec.category)} tone="accent" />
          </div>
          <h2 className="mt-2 text-base font-semibold text-text-primary">{rec.title}</h2>
          <p className="mt-1 text-xs text-text-secondary">{rec.reason}</p>
        </div>
        <div className="text-right">
          <p className="text-[11px] text-text-secondary">Expected impact</p>
          <FinancialValue
            amountMinor={decimalStringToMinor(rec.expected_impact)}
            currency={currency}
            className="text-base font-semibold"
          />
        </div>
      </div>

      <p className="mt-3 text-xs text-text-primary">{rec.impact_description}</p>

      <div className="mt-4 rounded-md border border-border bg-surface-subtle/40 p-3">
        <p className="text-[11px] font-semibold uppercase tracking-wide text-text-secondary">
          Next action
        </p>
        <p className="mt-1 text-xs text-text-primary">{rec.suggested_action}</p>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <Button variant="primary" size="sm" onClick={() => onCreate(rec)}>
          <Plus className="h-3.5 w-3.5" aria-hidden="true" />
          Create action plan
        </Button>
        <Button variant="secondary" size="sm" onClick={() => setExpanded((p) => !p)}>
          {expanded ? 'Hide details' : 'Supporting figures & risks'}
        </Button>
      </div>

      {expanded && (
        <div className="mt-4 grid gap-4 border-t border-border pt-4 text-xs sm:grid-cols-2">
          <div>
            <p className="mb-2 font-semibold text-text-primary">Supporting figures</p>
            {figures.length === 0 ? (
              <p className="text-text-secondary">No supporting figures.</p>
            ) : (
              <dl className="space-y-1.5">
                {figures.map(([key, value]) => (
                  <div key={key} className="flex items-start justify-between gap-3">
                    <dt className="text-text-secondary">{humanizeKey(key)}</dt>
                    <dd className="text-right font-medium tabular-nums text-text-primary">
                      {formatFigureValue(key, value, currency)}
                    </dd>
                  </div>
                ))}
              </dl>
            )}
          </div>
          <div>
            <p className="mb-2 font-semibold text-text-primary">Potential risks</p>
            {rec.potential_risks.length === 0 ? (
              <p className="text-text-secondary">No specific risks identified.</p>
            ) : (
              <ul className="list-disc space-y-1 pl-4 text-text-secondary">
                {rec.potential_risks.map((risk, idx) => (
                  <li key={idx}>{risk}</li>
                ))}
              </ul>
            )}
            <p className="mt-3 text-[11px] text-text-secondary">
              Calculation trace: {rec.calculation_trace}
            </p>
          </div>
        </div>
      )}
    </section>
  );
}

// ── Plan card ────────────────────────────────────────────────────────────────

interface PlanCardProps {
  plan: ActionPlanResponse;
  currency: CurrencyCode;
  onEdit: (plan: ActionPlanResponse) => void;
  onDecision: (plan: ActionPlanResponse, decision: 'approved' | 'rejected' | 'cancelled') => void;
  onVerify: (plan: ActionPlanResponse) => void;
  onHistory: (plan: ActionPlanResponse) => void;
  onTaskStatus: (plan: ActionPlanResponse, taskId: string, status: string) => Promise<void>;
  onAddTask: (plan: ActionPlanResponse, description: string, amount: string, dueDate: string) => Promise<void>;
  onDeleteTask: (plan: ActionPlanResponse, taskId: string) => Promise<void>;
  onComplete: (plan: ActionPlanResponse) => Promise<void>;
  onDeletePlan: (plan: ActionPlanResponse) => Promise<void>;
  busy: boolean;
}

function PlanCard({
  plan,
  currency,
  onEdit,
  onDecision,
  onVerify,
  onHistory,
  onTaskStatus,
  onAddTask,
  onDeleteTask,
  onComplete,
  onDeletePlan,
  busy,
}: PlanCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [newTask, setNewTask] = useState('');
  const [newTaskAmount, setNewTaskAmount] = useState('');
  const [newTaskDue, setNewTaskDue] = useState('');
  const progress = Number(plan.task_progress_pct || 0);
  const editable =
    plan.execution_status !== 'completed' &&
    plan.execution_status !== 'cancelled' &&
    plan.approval_status !== 'cancelled' &&
    plan.approval_status !== 'rejected';
  const canApprove = plan.approval_status === 'pending_approval';
  const canComplete = plan.approval_status === 'approved' && plan.execution_status === 'in_progress';
  const canCancel =
    plan.approval_status === 'pending_approval' ||
    (plan.approval_status === 'approved' &&
      plan.execution_status !== 'completed' &&
      plan.execution_status !== 'failed');

  const handleAddTask = async () => {
    if (!newTask.trim()) return;
    await onAddTask(plan, newTask.trim(), newTaskAmount, newTaskDue);
    setNewTask('');
    setNewTaskAmount('');
    setNewTaskDue('');
  };

  return (
    <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <FinancialStatusIndicator
              label={displayStatus(plan.approval_status)}
              tone={APPROVAL_TONE[plan.approval_status] ?? 'neutral'}
            />
            <FinancialStatusIndicator
              label={displayStatus(plan.execution_status)}
              tone={EXECUTION_TONE[plan.execution_status] ?? 'neutral'}
            />
            {plan.recommendation_category && (
              <FinancialStatusIndicator label={displayStatus(plan.recommendation_category)} tone="accent" />
            )}
            {plan.is_overdue && <FinancialStatusIndicator label="Overdue" tone="negative" />}
            {plan.latest_verification_status && (
              <FinancialStatusIndicator
                label={`Latest verification: ${displayStatus(plan.latest_verification_status)}`}
                tone={VERIFICATION_TONE[plan.latest_verification_status] ?? 'neutral'}
              />
            )}
          </div>
          <h2 className="mt-2 text-base font-semibold text-text-primary">
            {plan.title ?? plan.objective}
          </h2>
          {plan.title && plan.title !== plan.objective && (
            <p className="mt-0.5 text-xs text-text-secondary">{plan.objective}</p>
          )}
        </div>
        <div className="text-right text-xs">
          <p className="text-text-secondary">Target</p>
          <p className="font-semibold tabular-nums text-text-primary">
            {moneyOrDash(plan.target_amount, currency)}
          </p>
          {plan.monthly_contribution != null && (
            <p className="text-[11px] text-text-secondary">
              {moneyOrDash(plan.monthly_contribution, currency)} / month
            </p>
          )}
        </div>
      </div>

      <div className="mt-4 grid gap-3 text-xs sm:grid-cols-3">
        <div className="rounded-md border border-border bg-surface-subtle/40 p-2.5">
          <p className="text-text-secondary">Task progress</p>
          <p className="mt-0.5 font-semibold text-text-primary">
            {plan.task_completed}/{plan.task_total} ({progress.toFixed(0)}%)
          </p>
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-surface-subtle">
            <div
              className="h-full rounded-full bg-accent transition-all"
              style={{ width: `${Math.min(100, Math.max(0, progress))}%` }}
            />
          </div>
        </div>
        <div className="rounded-md border border-border bg-surface-subtle/40 p-2.5">
          <p className="text-text-secondary">Deadline</p>
          <p className="mt-0.5 font-semibold text-text-primary">
            {plan.target_date ? formatShortDate(plan.target_date) : 'No deadline'}
          </p>
          <p className="text-[11px] text-text-secondary">
            {plan.days_remaining != null
              ? plan.days_remaining >= 0
                ? `${plan.days_remaining} days remaining`
                : `${Math.abs(plan.days_remaining)} days overdue`
              : plan.duration_months
                ? `${plan.duration_months} months`
                : 'Flexible'}
          </p>
        </div>
        <div className="rounded-md border border-border bg-surface-subtle/40 p-2.5">
          <p className="text-text-secondary">Baseline & verifications</p>
          <p className="mt-0.5 font-semibold text-text-primary">
            {plan.verification_count} verification{plan.verification_count === 1 ? '' : 's'}
          </p>
          <p className="text-[11px] text-text-secondary">
            {plan.baseline_captured_at
              ? `Baseline captured ${formatShortDate(plan.baseline_captured_at)}`
              : 'Baseline will be captured on approval'}
          </p>
        </div>
      </div>

      {plan.decision_notes && (
        <p className="mt-3 rounded-md border border-border bg-surface-subtle/40 p-2.5 text-xs text-text-secondary">
          <span className="font-semibold text-text-primary">Decision notes: </span>
          {plan.decision_notes}
        </p>
      )}

      <div className="mt-4 flex flex-wrap gap-2">
        {plan.tasks.length > 0 && (
          <Button variant="secondary" size="sm" onClick={() => setExpanded((p) => !p)}>
            {expanded ? 'Hide tasks' : `Tasks (${plan.tasks.length})`}
          </Button>
        )}
        {canApprove && (
          <Button variant="primary" size="sm" disabled={busy} onClick={() => onDecision(plan, 'approved')}>
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            Approve
          </Button>
        )}
        {canApprove && (
          <Button variant="secondary" size="sm" disabled={busy} onClick={() => onDecision(plan, 'rejected')}>
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
            Reject
          </Button>
        )}
        {canComplete && (
          <Button variant="primary" size="sm" disabled={busy} onClick={() => void onComplete(plan)}>
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            Mark completed
          </Button>
        )}
        {editable && (
          <Button variant="secondary" size="sm" disabled={busy} onClick={() => onEdit(plan)}>
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            Edit
          </Button>
        )}
        <Button variant="secondary" size="sm" disabled={busy} onClick={() => onVerify(plan)}>
          <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
          Verify outcome
        </Button>
        <Button variant="ghost" size="sm" onClick={() => onHistory(plan)}>
          <History className="h-3.5 w-3.5" aria-hidden="true" />
          History
        </Button>
        {canCancel && (
          <Button variant="ghost" size="sm" disabled={busy} onClick={() => onDecision(plan, 'cancelled')}>
            Cancel plan
          </Button>
        )}
        {plan.execution_status !== 'in_progress' && (
          <Button variant="ghost" size="sm" disabled={busy} onClick={() => void onDeletePlan(plan)}>
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            Delete
          </Button>
        )}
      </div>

      {expanded && (
        <div className="mt-4 border-t border-border pt-4">
          <ul className="divide-y divide-border text-xs">
            {plan.tasks.map((task) => (
              <li key={task.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-text-primary">{task.task_description}</p>
                  <p className="text-text-secondary">
                    {task.due_date ? `Due ${formatShortDate(task.due_date)}` : 'No due date'}
                    {task.is_overdue ? ' · Overdue' : ''}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {task.target_amount && (
                    <FinancialValue
                      amountMinor={decimalStringToMinor(task.target_amount)}
                      currency={currency}
                      className="font-semibold"
                    />
                  )}
                  <FinancialStatusIndicator
                    label={`Verify: ${task.verification_status}`}
                    tone={task.verification_status === 'verified' ? 'positive' : 'warning'}
                  />
                  <select
                    value={task.completion_status}
                    disabled={!editable || busy}
                    onChange={(e) => void onTaskStatus(plan, task.id, e.target.value)}
                    className="rounded-md border border-border bg-surface px-2 py-1 text-xs text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
                  >
                    {TASK_STATUSES.map((status) => (
                      <option key={status} value={status}>
                        {displayStatus(status)}
                      </option>
                    ))}
                  </select>
                  {editable && (
                    <button
                      type="button"
                      aria-label="Delete task"
                      disabled={busy}
                      onClick={() => void onDeleteTask(plan, task.id)}
                      className="rounded-md p-1 text-text-secondary hover:bg-surface-subtle hover:text-negative disabled:opacity-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {editable && (
        <div className="mt-4 border-t border-border pt-4">
          {plan.tasks.length === 0 && (
            <p className="mb-2 text-xs text-text-secondary">No tasks yet. Break the plan into concrete steps.</p>
          )}
          <div className="flex flex-wrap items-end gap-2 text-xs">
            <div className="min-w-[180px] flex-1">
              <label className="mb-1 block font-medium text-text-secondary">Add task</label>
              <input
                value={newTask}
                onChange={(e) => setNewTask(e.target.value)}
                placeholder="Task description"
                className="w-full rounded-md border border-border bg-surface px-2.5 py-1.5 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
              />
            </div>
            <div className="w-28">
              <label className="mb-1 block font-medium text-text-secondary">Amount</label>
              <input
                type="number"
                min={0}
                value={newTaskAmount}
                onChange={(e) => setNewTaskAmount(e.target.value)}
                className="w-full rounded-md border border-border bg-surface px-2.5 py-1.5 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
              />
            </div>
            <div className="w-36">
              <label className="mb-1 block font-medium text-text-secondary">Due date</label>
              <input
                type="date"
                value={newTaskDue}
                onChange={(e) => setNewTaskDue(e.target.value)}
                className="w-full rounded-md border border-border bg-surface px-2.5 py-1.5 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
              />
            </div>
            <Button
              variant="secondary"
              size="sm"
              disabled={!newTask.trim() || busy}
              onClick={() => void handleAddTask()}
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Add
            </Button>
          </div>
        </div>
      )}
    </section>
  );
}

// ── Verification card ────────────────────────────────────────────────────────

function MetricRow({ metric, currency }: { metric: MetricComparison; currency: CurrencyCode }) {
  const isCurrency = metric.metric !== 'Task Completion';
  return (
    <tr className="border-b border-border last:border-0">
      <td className="py-2 pr-3 font-medium text-text-primary">{metric.metric}</td>
      <td className="py-2 pr-3 text-right tabular-nums">
        {isCurrency ? moneyOrDash(metric.expected, currency) : metric.expected ? `${metric.expected}%` : '—'}
      </td>
      <td className="py-2 pr-3 text-right tabular-nums">
        {isCurrency ? moneyOrDash(metric.actual, currency) : metric.actual ? `${Number(metric.actual).toFixed(1)}%` : '—'}
      </td>
      <td
        className={`py-2 pr-3 text-right font-medium tabular-nums ${
          metric.achieved ? 'text-positive' : 'text-negative'
        }`}
      >
        {metric.difference != null
          ? isCurrency
            ? moneyOrDash(metric.difference, currency)
            : `${Number(metric.difference).toFixed(1)}%`
          : '—'}
      </td>
      <td className="py-2 text-right">
        <FinancialStatusIndicator
          label={metric.achieved ? 'Met' : 'Missed'}
          tone={metric.achieved ? 'positive' : 'negative'}
        />
      </td>
      <td className="py-2 pl-3 text-[11px] text-text-secondary">{metric.note}</td>
    </tr>
  );
}

function VerificationCard({
  verification,
  currency,
}: {
  verification: OutcomeVerificationResponse;
  currency: CurrencyCode;
}) {
  return (
    <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <FinancialStatusIndicator
              label={displayStatus(verification.overall_status)}
              tone={VERIFICATION_TONE[verification.overall_status] ?? 'neutral'}
            />
            {verification.category && (
              <FinancialStatusIndicator label={displayStatus(verification.category)} tone="accent" />
            )}
          </div>
          <h2 className="mt-2 text-base font-semibold text-text-primary">
            {verification.objective || 'Outcome verification'}
          </h2>
          <p className="mt-0.5 text-xs text-text-secondary">
            {formatShortDate(verification.verification_period_start)} –{' '}
            {formatShortDate(verification.verification_period_end)} · Verified{' '}
            {new Date(verification.verified_at).toLocaleString('en-IN')}
          </p>
        </div>
        <div className="text-right text-xs">
          <p className="text-text-secondary">Achievement score</p>
          <p className="text-lg font-bold tabular-nums text-text-primary">
            {Number(verification.achievement_score).toFixed(1)}%
          </p>
          {verification.financial_improvement != null && (
            <p
              className={`text-[11px] font-medium ${
                Number(verification.financial_improvement) >= 0 ? 'text-positive' : 'text-negative'
              }`}
            >
              Savings change vs baseline:{' '}
              {moneyOrDash(verification.financial_improvement, currency)}
            </p>
          )}
        </div>
      </div>

      {verification.metrics.length > 0 && (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[640px] text-xs">
            <thead>
              <tr className="border-b border-border text-left text-text-secondary">
                <th className="pb-2 pr-3 font-medium">Metric</th>
                <th className="pb-2 pr-3 text-right font-medium">Expected</th>
                <th className="pb-2 pr-3 text-right font-medium">Actual</th>
                <th className="pb-2 pr-3 text-right font-medium">Difference</th>
                <th className="pb-2 text-right font-medium">Goal</th>
                <th className="pb-2 pl-3 font-medium">Result</th>
              </tr>
            </thead>
            <tbody>
              {verification.metrics.map((metric) => (
                <MetricRow key={metric.metric} metric={metric} currency={currency} />
              ))}
            </tbody>
          </table>
        </div>
      )}

      {verification.failure_reasons.length > 0 && (
        <div className="mt-4 rounded-md border border-warning/30 bg-warning-subtle/40 p-3 text-xs">
          <p className="flex items-center gap-1.5 font-semibold text-text-primary">
            <AlertTriangle className="h-3.5 w-3.5 text-warning" aria-hidden="true" />
            Missed targets & observed shortfalls
          </p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4 text-text-secondary">
            {verification.failure_reasons.map((reason, idx) => (
              <li key={idx}>{reason}</li>
            ))}
          </ul>
        </div>
      )}

      {verification.notes && (
        <p className="mt-3 text-xs text-text-secondary">
          <span className="font-semibold text-text-primary">Notes: </span>
          {verification.notes}
        </p>
      )}

      <p className="mt-3 rounded-md bg-surface-subtle/60 px-3 py-2 text-[11px] text-text-secondary">
        {verification.attribution_note}
      </p>
    </section>
  );
}

// ── Page ─────────────────────────────────────────────────────────────────────

const PLAN_FILTERS = [
  { value: 'all', label: 'All plans' },
  { value: 'pending', label: 'Pending approval' },
  { value: 'active', label: 'Active' },
  { value: 'completed', label: 'Completed' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'cancelled', label: 'Cancelled' },
] as const;

type PlanFilter = (typeof PLAN_FILTERS)[number]['value'];

function matchesFilter(plan: ActionPlanResponse, filter: PlanFilter): boolean {
  switch (filter) {
    case 'pending':
      return plan.approval_status === 'pending_approval';
    case 'active':
      return (
        plan.approval_status === 'approved' &&
        (plan.execution_status === 'proposed' || plan.execution_status === 'in_progress')
      );
    case 'completed':
      return plan.execution_status === 'completed';
    case 'rejected':
      return plan.approval_status === 'rejected';
    case 'cancelled':
      return plan.approval_status === 'cancelled' || plan.execution_status === 'cancelled';
    default:
      return true;
  }
}

export function ActionCentrePage() {
  const { user } = useFinancialStore();
  const currency = user.preferredCurrency as CurrencyCode;

  const [tab, setTab] = useState('recommendations');
  const [recommendations, setRecommendations] = useState<RecommendationResponse[]>([]);
  const [snapshotNote, setSnapshotNote] = useState('');
  const [recsLoading, setRecsLoading] = useState(true);
  const [recsError, setRecsError] = useState<string | null>(null);

  const [plans, setPlans] = useState<ActionPlanResponse[]>([]);
  const [plansLoading, setPlansLoading] = useState(true);
  const [plansError, setPlansError] = useState<string | null>(null);
  const [planFilter, setPlanFilter] = useState<PlanFilter>('all');

  const [verifications, setVerifications] = useState<OutcomeVerificationResponse[]>([]);
  const [effectiveness, setEffectiveness] = useState<RecommendationEffectivenessResponse[]>([]);
  const [perfLoading, setPerfLoading] = useState(true);
  const [perfError, setPerfError] = useState<string | null>(null);

  const [actionBusy, setActionBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const [createRec, setCreateRec] = useState<RecommendationResponse | null>(null);
  const [editPlan, setEditPlan] = useState<ActionPlanResponse | null>(null);
  const [decisionState, setDecisionState] = useState<{
    plan: ActionPlanResponse;
    decision: 'approved' | 'rejected' | 'cancelled';
  } | null>(null);
  const [verifyPlan, setVerifyPlan] = useState<ActionPlanResponse | null>(null);
  const [historyPlan, setHistoryPlan] = useState<ActionPlanResponse | null>(null);

  const loadRecommendations = useCallback(async () => {
    setRecsLoading(true);
    setRecsError(null);
    try {
      const res = await optimisationApi.getRecommendations();
      setRecommendations(res.recommendations);
      setSnapshotNote(res.snapshot_note);
    } catch (err) {
      setRecsError(formatApiErrorMessage(err, 'Unable to load recommendations.'));
    } finally {
      setRecsLoading(false);
    }
  }, []);

  const loadPlans = useCallback(async () => {
    setPlansLoading(true);
    setPlansError(null);
    try {
      const res = await optimisationApi.listActionPlans({ page: 1, page_size: 100 });
      setPlans(res.items);
    } catch (err) {
      setPlansError(formatApiErrorMessage(err, 'Unable to load action plans.'));
    } finally {
      setPlansLoading(false);
    }
  }, []);

  const loadPerformance = useCallback(async () => {
    setPerfLoading(true);
    setPerfError(null);
    try {
      const [verificationRes, effectivenessRes] = await Promise.all([
        optimisationApi.listOutcomeVerifications({ page: 1, page_size: 100 }),
        optimisationApi.listEffectiveness({ page: 1, page_size: 100 }),
      ]);
      setVerifications(verificationRes.items);
      setEffectiveness(effectivenessRes.items);
    } catch (err) {
      setPerfError(formatApiErrorMessage(err, 'Unable to load verification history.'));
    } finally {
      setPerfLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRecommendations();
    void loadPlans();
    void loadPerformance();
  }, [loadRecommendations, loadPlans, loadPerformance]);

  const replacePlan = useCallback((updated: ActionPlanResponse) => {
    setPlans((prev) => prev.map((plan) => (plan.id === updated.id ? updated : plan)));
  }, []);

  const runPlanAction = useCallback(
    async (action: () => Promise<ActionPlanResponse | void>) => {
      setActionBusy(true);
      setActionError(null);
      try {
        const result = await action();
        if (result) replacePlan(result);
      } catch (err) {
        setActionError(formatApiErrorMessage(err, 'Action failed.'));
      } finally {
        setActionBusy(false);
      }
    },
    [replacePlan],
  );

  const filteredPlans = useMemo(
    () => plans.filter((plan) => matchesFilter(plan, planFilter)),
    [plans, planFilter],
  );

  const pendingCount = plans.filter((p) => p.approval_status === 'pending_approval').length;
  const activeCount = plans.filter((p) => matchesFilter(p, 'active')).length;
  const completedCount = plans.filter((p) => matchesFilter(p, 'completed')).length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Action Centre"
        description="Optimisation recommendations, approved action plans, task tracking, and outcome verification."
        meta={
          <span>
            {pendingCount} pending · {activeCount} active · {completedCount} completed ·{' '}
            {verifications.length} verification{verifications.length === 1 ? '' : 's'}
          </span>
        }
        actions={
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              void loadRecommendations();
              void loadPlans();
              void loadPerformance();
            }}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </Button>
        }
      />

      {actionError && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-md border border-negative/25 bg-negative-subtle/40 px-3 py-2 text-xs text-negative"
        >
          <span>{actionError}</span>
          <button type="button" onClick={() => setActionError(null)} className="font-semibold">
            Dismiss
          </button>
        </div>
      )}

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList>
          <TabsTrigger value="recommendations">
            <Sparkles className="mr-1 inline h-3.5 w-3.5" aria-hidden="true" />
            Recommendations ({recommendations.length})
          </TabsTrigger>
          <TabsTrigger value="plans">
            <ClipboardList className="mr-1 inline h-3.5 w-3.5" aria-hidden="true" />
            Action Plans ({plans.length})
          </TabsTrigger>
          <TabsTrigger value="verification">
            <ShieldCheck className="mr-1 inline h-3.5 w-3.5" aria-hidden="true" />
            Outcome Verification ({verifications.length})
          </TabsTrigger>
        </TabsList>

        {/* Recommendations */}
        <TabsContent value="recommendations" className="mt-4 space-y-4">
          {recsLoading && recommendations.length === 0 ? (
            <div className="space-y-4">
              <LoadingSkeleton className="h-36 w-full" />
              <LoadingSkeleton className="h-36 w-full" />
            </div>
          ) : recsError && recommendations.length === 0 ? (
            <ErrorState
              title="Unable to load recommendations"
              description={recsError}
              onRetry={() => void loadRecommendations()}
            />
          ) : recommendations.length === 0 ? (
            <EmptyState
              title="No optimisation opportunities found"
              description="Recommendations appear when the engine identifies potential improvements in your expenses, debt, savings, investments, or tax position."
            />
          ) : (
            <>
              {snapshotNote && (
                <p className="rounded-md border border-border bg-surface-subtle/50 px-3 py-2 text-[11px] text-text-secondary">
                  {snapshotNote}
                </p>
              )}
              {recommendations.map((rec) => (
                <RecommendationCard
                  key={rec.id}
                  rec={rec}
                  currency={currency}
                  onCreate={(selected) => setCreateRec(selected)}
                />
              ))}
            </>
          )}
        </TabsContent>

        {/* Action plans */}
        <TabsContent value="plans" className="mt-4 space-y-4">
          <div className="flex flex-wrap items-center gap-1.5">
            {PLAN_FILTERS.map((filter) => (
              <button
                key={filter.value}
                type="button"
                onClick={() => setPlanFilter(filter.value)}
                className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                  planFilter === filter.value
                    ? 'border-accent bg-accent-subtle text-accent'
                    : 'border-border bg-surface text-text-secondary hover:bg-surface-subtle hover:text-text-primary'
                }`}
              >
                {filter.label}
              </button>
            ))}
          </div>

          {plansLoading && plans.length === 0 ? (
            <LoadingSkeleton className="h-40 w-full" />
          ) : plansError && plans.length === 0 ? (
            <ErrorState
              title="Unable to load action plans"
              description={plansError}
              onRetry={() => void loadPlans()}
            />
          ) : filteredPlans.length === 0 ? (
            <EmptyState
              title={plans.length === 0 ? 'No action plans yet' : 'No plans match this filter'}
              description={
                plans.length === 0
                  ? 'Create a plan from a Stage 11 recommendation to set targets, deadlines, and tasks.'
                  : 'Try selecting a different status filter.'
              }
              action={
                plans.length === 0 ? (
                  <Button variant="primary" size="sm" onClick={() => setTab('recommendations')}>
                    View recommendations
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <div className="space-y-4">
              {filteredPlans.map((plan) => (
                <PlanCard
                  key={plan.id}
                  plan={plan}
                  currency={currency}
                  busy={actionBusy}
                  onEdit={setEditPlan}
                  onDecision={(p, decision) => setDecisionState({ plan: p, decision })}
                  onVerify={setVerifyPlan}
                  onHistory={setHistoryPlan}
                  onTaskStatus={(p, taskId, status) =>
                    runPlanAction(() =>
                      optimisationApi.updateTask(p.id, taskId, {
                        completion_status: status as 'pending' | 'in_progress' | 'completed' | 'skipped',
                      }),
                    )
                  }
                  onAddTask={(p, description, amount, dueDate) =>
                    runPlanAction(() =>
                      optimisationApi.addTask(p.id, {
                        task_description: description,
                        target_amount: toNumberOrNull(amount),
                        due_date: dueDate || null,
                      }),
                    )
                  }
                  onDeleteTask={(p, taskId) =>
                    runPlanAction(() => optimisationApi.deleteTask(p.id, taskId))
                  }
                  onComplete={(p) =>
                    runPlanAction(() =>
                      optimisationApi.updateActionPlan(p.id, { execution_status: 'completed' }),
                    )
                  }
                  onDeletePlan={async (p) => {
                    setActionBusy(true);
                    setActionError(null);
                    try {
                      await optimisationApi.deleteActionPlan(p.id);
                      setPlans((prev) => prev.filter((plan) => plan.id !== p.id));
                    } catch (err) {
                      setActionError(formatApiErrorMessage(err, 'Unable to delete action plan.'));
                    } finally {
                      setActionBusy(false);
                    }
                  }}
                />
              ))}
            </div>
          )}
        </TabsContent>

        {/* Outcome verification */}
        <TabsContent value="verification" className="mt-4 space-y-4">
          {perfLoading && verifications.length === 0 && effectiveness.length === 0 ? (
            <LoadingSkeleton className="h-40 w-full" />
          ) : perfError && verifications.length === 0 && effectiveness.length === 0 ? (
            <ErrorState
              title="Unable to load outcome verification history"
              description={perfError}
              onRetry={() => void loadPerformance()}
            />
          ) : (
            <>
              {effectiveness.length > 0 && (
                <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
                  <h2 className="text-sm font-semibold text-text-primary">
                    Recommendation Effectiveness History
                  </h2>
                  <p className="mt-1 text-xs text-text-secondary">
                    Verified outcomes feed back into future recommendation prioritisation. Degraded
                    effectiveness lowers priority; consistently strong results can raise it.
                  </p>
                  <div className="mt-4 overflow-x-auto">
                    <table className="w-full min-w-[560px] text-xs">
                      <thead>
                        <tr className="border-b border-border text-left text-text-secondary">
                          <th className="pb-2 pr-3 font-medium">Recommendation</th>
                          <th className="pb-2 pr-3 text-right font-medium">Attempts</th>
                          <th className="pb-2 pr-3 text-right font-medium">Achieved</th>
                          <th className="pb-2 pr-3 text-right font-medium">Partial</th>
                          <th className="pb-2 pr-3 text-right font-medium">Not achieved</th>
                          <th className="pb-2 pr-3 text-right font-medium">Avg score</th>
                          <th className="pb-2 text-right font-medium">Last status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {effectiveness.map((row) => (
                          <tr key={row.id} className="border-b border-border last:border-0">
                            <td className="py-2 pr-3 font-medium text-text-primary">
                              {row.recommendation_key}
                              {row.category && (
                                <span className="ml-1.5 text-[11px] text-text-secondary">
                                  ({displayStatus(row.category)})
                                </span>
                              )}
                            </td>
                            <td className="py-2 pr-3 text-right tabular-nums">{row.attempts}</td>
                            <td className="py-2 pr-3 text-right tabular-nums text-positive">
                              {row.achieved_count}
                            </td>
                            <td className="py-2 pr-3 text-right tabular-nums text-warning">
                              {row.partially_achieved_count}
                            </td>
                            <td className="py-2 pr-3 text-right tabular-nums text-negative">
                              {row.not_achieved_count}
                            </td>
                            <td className="py-2 pr-3 text-right tabular-nums">
                              {Number(row.average_achievement_pct).toFixed(1)}%
                            </td>
                            <td className="py-2 text-right">
                              {row.last_status ? (
                                <FinancialStatusIndicator
                                  label={displayStatus(row.last_status)}
                                  tone={VERIFICATION_TONE[row.last_status] ?? 'neutral'}
                                />
                              ) : (
                                '—'
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}

              {verifications.length === 0 ? (
                <EmptyState
                  title="No outcome verifications yet"
                  description="Run 'Verify outcome' on an action plan to compare expected results against actual recorded transactions."
                />
              ) : (
                <div className="space-y-4">
                  {verifications.map((verification) => (
                    <VerificationCard
                      key={verification.id ?? `${verification.action_plan_id}-${verification.verified_at}`}
                      verification={verification}
                      currency={currency}
                    />
                  ))}
                </div>
              )}
            </>
          )}
        </TabsContent>
      </Tabs>

      <CreatePlanDialog
        open={createRec !== null}
        onOpenChange={(open) => {
          if (!open) setCreateRec(null);
        }}
        recommendation={createRec}
        currency={currency}
        onCreated={(plan) => {
          setPlans((prev) => [plan, ...prev]);
          setTab('plans');
        }}
      />

      <EditPlanDialog
        open={editPlan !== null}
        onOpenChange={(open) => {
          if (!open) setEditPlan(null);
        }}
        plan={editPlan}
        currency={currency}
        onUpdated={(updated) => {
          replacePlan(updated);
          setEditPlan(null);
        }}
      />

      <DecisionDialog
        open={decisionState !== null}
        onOpenChange={(open) => {
          if (!open) setDecisionState(null);
        }}
        plan={decisionState?.plan ?? null}
        decision={decisionState?.decision ?? null}
        onUpdated={(updated) => {
          replacePlan(updated);
          setDecisionState(null);
        }}
      />

      <VerifyDialog
        open={verifyPlan !== null}
        onOpenChange={(open) => {
          if (!open) setVerifyPlan(null);
        }}
        plan={verifyPlan}
        onVerified={(verification) => {
          setVerifications((prev) => [verification, ...prev]);
          setTab('verification');
          void loadPlans();
          void loadPerformance();
        }}
      />

      <HistoryDialog
        open={historyPlan !== null}
        onOpenChange={(open) => {
          if (!open) setHistoryPlan(null);
        }}
        plan={historyPlan}
      />
    </div>
  );
}
