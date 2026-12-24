import { useEffect } from 'react';
import { Lock } from 'lucide-react';
import { decimalStringToMinor } from '@/api/mappers';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { formatShortDate } from '@/lib/currency';

export function ActionCentrePage() {
  const {
    user,
    persistedActions,
    intelligenceLoading,
    intelligenceError,
    loadIntelligenceData,
  } = useFinancialStore();

  useEffect(() => {
    void loadIntelligenceData();
  }, [loadIntelligenceData]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Action Centre"
        description="Persisted financial action plans, tasks, and outcome verification statuses."
        meta={<span>Approval & Outcome Verification · Deferred to Stage 4</span>}
        actions={
          <Button
            variant="secondary"
            size="md"
            disabled
            title="Action approval and outcome verification will be enabled in Stage 4."
          >
            <Lock className="h-3.5 w-3.5" aria-hidden="true" />
            Approve / Verify (Stage 4)
          </Button>
        }
      />

      {intelligenceLoading && persistedActions.length === 0 ? (
        <LoadingSkeleton className="h-32 w-full" />
      ) : intelligenceError && persistedActions.length === 0 ? (
        <ErrorState
          title="Unable to load action plans"
          description={intelligenceError}
          onRetry={() => void loadIntelligenceData()}
        />
      ) : persistedActions.length === 0 ? (
        <EmptyState
          title="No persisted action plans"
          description="Approved action plans and verified financial outcomes will appear here once the Stage 4 Action & Verification engine is enabled."
        />
      ) : (
        <div className="space-y-4">
          {persistedActions.map((plan) => (
            <section
              key={plan.id}
              className="rounded-lg border border-border bg-surface p-5 shadow-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-text-primary">{plan.objective}</h2>
                  <p className="text-xs text-text-secondary">{plan.expected_outcome}</p>
                </div>
                <div className="flex items-center gap-2">
                  <FinancialStatusIndicator label={plan.approval_status} tone="accent" />
                  <FinancialStatusIndicator label={plan.execution_status} tone="neutral" />
                </div>
              </div>

              {plan.tasks.length > 0 && (
                <ul className="mt-4 divide-y divide-border text-xs">
                  {plan.tasks.map((task) => (
                    <li key={task.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                      <div>
                        <p className="font-medium text-text-primary">{task.task_description}</p>
                        <p className="text-text-secondary">
                          {task.due_date ? `Due ${formatShortDate(task.due_date)}` : 'No due date'}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        {task.target_amount && (
                          <FinancialValue
                            amountMinor={decimalStringToMinor(task.target_amount)}
                            currency={user.preferredCurrency}
                            className="font-semibold"
                          />
                        )}
                        <FinancialStatusIndicator label={task.completion_status} tone="neutral" />
                        <FinancialStatusIndicator
                          label={`Verify: ${task.verification_status}`}
                          tone={task.verification_status === 'verified' ? 'positive' : 'warning'}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
