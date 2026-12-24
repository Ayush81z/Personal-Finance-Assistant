import { useEffect, useState } from 'react';
import { Lock } from 'lucide-react';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';

export function ScenarioLabPage() {
  const {
    persistedScenarios,
    intelligenceLoading,
    intelligenceError,
    loadIntelligenceData,
  } = useFinancialStore();

  const [draftCutRupees, setDraftCutRupees] = useState('5000');
  const [draftExtraSavingsRupees, setDraftExtraSavingsRupees] = useState('10000');

  useEffect(() => {
    void loadIntelligenceData();
  }, [loadIntelligenceData]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Scenario Lab"
        description="Read-only view of persisted financial scenarios and optimisation strategies."
        meta={<span>Optimisation Engine · Deferred to Stage 4</span>}
        actions={
          <Button
            variant="secondary"
            size="md"
            disabled
            title="Strategy optimisation will be enabled in Stage 4."
          >
            <Lock className="h-3.5 w-3.5" aria-hidden="true" />
            Run optimisation (Stage 4)
          </Button>
        }
      />

      {/* Local Draft Assumption Controls (never mutate financial records) */}
      <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-text-primary">
              Local Draft Assumptions
            </h2>
            <p className="text-xs text-text-secondary">
              Draft parameters stay in local UI state only and do not modify PostgreSQL records.
            </p>
          </div>
          <FinancialStatusIndicator label="Local draft only" tone="neutral" />
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="sc-cut" className="block text-xs font-medium text-text-primary">
              Discretionary reduction target (INR/mo)
            </label>
            <input
              id="sc-cut"
              type="number"
              min="0"
              value={draftCutRupees}
              onChange={(e) => setDraftCutRupees(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm tabular-nums"
            />
          </div>
          <div>
            <label htmlFor="sc-save" className="block text-xs font-medium text-text-primary">
              Target monthly reserve allocation (INR/mo)
            </label>
            <input
              id="sc-save"
              type="number"
              min="0"
              value={draftExtraSavingsRupees}
              onChange={(e) => setDraftExtraSavingsRupees(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm tabular-nums"
            />
          </div>
        </div>
      </section>

      {intelligenceLoading && persistedScenarios.length === 0 ? (
        <LoadingSkeleton className="h-32 w-full" />
      ) : intelligenceError && persistedScenarios.length === 0 ? (
        <ErrorState
          title="Unable to load scenarios"
          description={intelligenceError}
          onRetry={() => void loadIntelligenceData()}
        />
      ) : persistedScenarios.length === 0 ? (
        <EmptyState
          title="No persisted scenarios found"
          description="The Stage 4 mathematical optimisation engine will persist feasible financial strategies here. No fake optimisation results are generated."
        />
      ) : (
        <div className="space-y-4">
          {persistedScenarios.map((sc) => (
            <section
              key={sc.id}
              className="rounded-lg border border-border bg-surface p-5 shadow-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-text-primary">{sc.scenario_name}</h2>
                  <p className="text-xs text-text-secondary">{sc.objective}</p>
                </div>
                <div className="flex items-center gap-2">
                  <FinancialStatusIndicator label={sc.provenance} tone="warning" />
                  <FinancialStatusIndicator label={sc.status} tone="accent" />
                </div>
              </div>
              {sc.strategies.length > 0 && (
                <ul className="mt-4 divide-y divide-border text-xs">
                  {sc.strategies.map((st) => (
                    <li key={st.id} className="flex items-center justify-between py-2.5">
                      <span className="font-medium text-text-primary">{st.strategy_name}</span>
                      <FinancialStatusIndicator label={st.feasibility_status} tone="neutral" />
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
