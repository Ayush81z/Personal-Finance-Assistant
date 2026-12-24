import { useMemo, useState } from 'react';
import { ConfirmDialog, Drawer } from '@/components/shared/Dialog';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { Tabs, TabsList, TabsTrigger } from '@/components/shared/Tabs';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { formatShortDate } from '@/lib/currency';
import type { FinancialAction, FinancialStatusTone } from '@/types/financial';

const STATUS_META: Record<
  FinancialAction['status'],
  { label: string; tone: FinancialStatusTone }
> = {
  proposed: { label: 'Proposed', tone: 'neutral' },
  pending_approval: { label: 'Pending approval', tone: 'warning' },
  approved: { label: 'Approved', tone: 'accent' },
  in_progress: { label: 'In progress', tone: 'accent' },
  completed: { label: 'Completed (Unverified)', tone: 'warning' },
  verified: { label: 'Verified outcome', tone: 'positive' },
  rejected: { label: 'Rejected', tone: 'negative' },
  cancelled: { label: 'Cancelled', tone: 'neutral' },
  failed: { label: 'Failed', tone: 'negative' },
};

export function ActionCentrePage() {
  const { actions, updateActionStatus } = useFinancialStore();
  const { pushToast } = useToast();

  const [tab, setTab] = useState<'all' | 'pending' | 'active' | 'done' | 'closed'>('all');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [confirmState, setConfirmState] = useState<{
    action: FinancialAction;
    nextStatus: FinancialAction['status'];
    title: string;
    description: string;
    destructive?: boolean;
  } | null>(null);

  const filtered = useMemo(() => {
    if (tab === 'pending') {
      return actions.filter((a) => a.status === 'proposed' || a.status === 'pending_approval');
    }
    if (tab === 'active') {
      return actions.filter((a) => a.status === 'approved' || a.status === 'in_progress');
    }
    if (tab === 'done') {
      return actions.filter((a) => a.status === 'completed' || a.status === 'verified');
    }
    if (tab === 'closed') {
      return actions.filter(
        (a) => a.status === 'rejected' || a.status === 'cancelled' || a.status === 'failed',
      );
    }
    return actions;
  }, [actions, tab]);

  const activeAction = useMemo(
    () => actions.find((a) => a.id === selectedId) ?? null,
    [actions, selectedId],
  );

  const handleConfirm = () => {
    if (!confirmState) return;
    const { action, nextStatus } = confirmState;
    const observed =
      nextStatus === 'verified'
        ? action.observedImpactMinor ?? action.expectedImpactMinor
        : undefined;
    const note =
      nextStatus === 'verified'
        ? 'Simulated outcome verification matched expected reserve allocation.'
        : undefined;

    updateActionStatus(action.id, nextStatus, observed, note);
    pushToast({
      title: `Action marked "${STATUS_META[nextStatus].label}"`,
      description: `${action.title} (simulated execution only).`,
      tone: nextStatus === 'rejected' ? 'warning' : 'positive',
    });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Action Centre"
        description="Review proposed financial actions, manage approvals, and verify expected vs observed outcomes."
        meta={
          <>
            <FinancialStatusIndicator label="Simulated Execution Only" tone="warning" />
            <span aria-hidden="true">·</span>
            <span>Completed actions require separate outcome verification</span>
          </>
        }
      />

      <Tabs value={tab} onValueChange={(v) => setTab(v as typeof tab)}>
        <TabsList>
          <TabsTrigger value="all">All ({actions.length})</TabsTrigger>
          <TabsTrigger value="pending">Pending approval</TabsTrigger>
          <TabsTrigger value="active">Approved & In progress</TabsTrigger>
          <TabsTrigger value="done">Completed & Verified</TabsTrigger>
          <TabsTrigger value="closed">Rejected / Closed</TabsTrigger>
        </TabsList>
      </Tabs>

      <div className="grid gap-4 md:grid-cols-2">
        {filtered.map((action) => {
          const meta = STATUS_META[action.status];
          return (
            <article
              key={action.id}
              onClick={() => setSelectedId(action.id)}
              className="cursor-pointer rounded-lg border border-border bg-surface p-5 shadow-xs transition-colors hover:border-border-strong"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-sm font-semibold text-text-primary">{action.title}</h2>
                  <p className="mt-1 text-xs text-text-secondary">{action.reason}</p>
                </div>
                <FinancialStatusIndicator label={meta.label} tone={meta.tone} />
              </div>

              <dl className="mt-4 grid grid-cols-2 gap-3 border-t border-border pt-3 text-xs">
                <div>
                  <dt className="text-text-secondary">Expected impact</dt>
                  <dd className="mt-0.5 font-semibold text-text-primary">
                    <FinancialValue amountMinor={action.expectedImpactMinor} />
                  </dd>
                </div>
                <div>
                  <dt className="text-text-secondary">Observed outcome</dt>
                  <dd className="mt-0.5 font-semibold text-text-primary">
                    {typeof action.observedImpactMinor === 'number' ? (
                      <FinancialValue
                        amountMinor={action.observedImpactMinor}
                        className="text-positive"
                      />
                    ) : (
                      <span className="text-text-secondary">Pending verification</span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-text-secondary">Deadline</dt>
                  <dd className="mt-0.5 text-text-primary tabular-nums">
                    {formatShortDate(action.deadline)}
                  </dd>
                </div>
                <div>
                  <dt className="text-text-secondary">Source scenario</dt>
                  <dd className="mt-0.5 truncate text-text-primary">{action.sourceScenario}</dd>
                </div>
              </dl>

              <p className="mt-3 text-[11px] text-text-secondary">{action.effortOrCost}</p>
            </article>
          );
        })}
      </div>

      {/* Action Details Drawer */}
      <Drawer
        open={Boolean(activeAction)}
        onOpenChange={(open) => {
          if (!open) setSelectedId(null);
        }}
        title={activeAction?.title ?? 'Action Details'}
        description="Simulated approval & outcome verification workflow. No real transactions are executed."
      >
        {activeAction && (
          <div className="space-y-5">
            <div className="rounded-lg border border-border bg-bg p-4 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-text-primary">Current status</span>
                <FinancialStatusIndicator
                  label={STATUS_META[activeAction.status].label}
                  tone={STATUS_META[activeAction.status].tone}
                />
              </div>
              <p className="mt-2 text-text-secondary">{activeAction.reason}</p>
            </div>

            <dl className="divide-y divide-border rounded-lg border border-border bg-surface px-4 text-xs">
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Source scenario</dt>
                <dd className="font-medium text-text-primary">{activeAction.sourceScenario}</dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Effort / cost</dt>
                <dd className="text-text-primary">{activeAction.effortOrCost}</dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Deadline</dt>
                <dd className="tabular-nums text-text-primary">
                  {formatShortDate(activeAction.deadline)}
                </dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Expected financial impact</dt>
                <dd className="font-semibold">
                  <FinancialValue amountMinor={activeAction.expectedImpactMinor} />
                </dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Observed financial outcome</dt>
                <dd className="font-semibold">
                  {typeof activeAction.observedImpactMinor === 'number' ? (
                    <FinancialValue
                      amountMinor={activeAction.observedImpactMinor}
                      className="text-positive"
                    />
                  ) : (
                    <span className="text-text-secondary">Not yet verified</span>
                  )}
                </dd>
              </div>
            </dl>

            {activeAction.verificationNote && (
              <p className="rounded-md border border-positive/25 bg-positive-subtle/50 p-3 text-xs text-text-primary">
                {activeAction.verificationNote}
              </p>
            )}

            <div className="flex flex-wrap gap-2 pt-2">
              {(activeAction.status === 'proposed' || activeAction.status === 'pending_approval') && (
                <>
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() =>
                      setConfirmState({
                        action: activeAction,
                        nextStatus: 'approved',
                        title: 'Approve financial action?',
                        description:
                          'Approving marks this simulated action ready for execution tracking. No real bank transfer will occur.',
                      })
                    }
                  >
                    Approve action
                  </Button>
                  <Button
                    variant="danger"
                    size="sm"
                    onClick={() =>
                      setConfirmState({
                        action: activeAction,
                        nextStatus: 'rejected',
                        title: 'Reject financial action?',
                        description: 'This action will be moved to Rejected.',
                        destructive: true,
                      })
                    }
                  >
                    Reject
                  </Button>
                </>
              )}

              {(activeAction.status === 'approved' || activeAction.status === 'in_progress') && (
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() =>
                    setConfirmState({
                      action: activeAction,
                      nextStatus: 'completed',
                      title: 'Mark action as completed?',
                      description:
                        'Completed actions remain distinct from Verified outcomes until observed results are confirmed.',
                    })
                  }
                >
                  Mark completed
                </Button>
              )}

              {activeAction.status === 'completed' && (
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() =>
                    setConfirmState({
                      action: activeAction,
                      nextStatus: 'verified',
                      title: 'Verify observed outcome?',
                      description:
                        'Confirm that observed financial results match the expected impact in your Digital Twin.',
                    })
                  }
                >
                  Verify outcome
                </Button>
              )}
            </div>
          </div>
        )}
      </Drawer>

      <ConfirmDialog
        open={Boolean(confirmState)}
        onOpenChange={(open) => {
          if (!open) setConfirmState(null);
        }}
        title={confirmState?.title ?? 'Confirm'}
        description={confirmState?.description ?? ''}
        destructive={confirmState?.destructive}
        onConfirm={handleConfirm}
      />
    </div>
  );
}
