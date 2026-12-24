import { useEffect } from 'react';
import { LineChart, Lock } from 'lucide-react';
import { decimalStringToMinor } from '@/api/mappers';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { formatShortDate } from '@/lib/currency';

export function ForecastsPage() {
  const {
    user,
    forecastRuns,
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
        title="Forecasts"
        description="Persisted predictive cash-flow and obligation runs from the PostgreSQL intelligence store."
        meta={<span>ML Forecasting Engine · Deferred to Stage 4</span>}
        actions={
          <Button
            variant="secondary"
            size="md"
            disabled
            title="Forecast generation will be enabled when the ML engine is implemented in Stage 4."
          >
            <Lock className="h-3.5 w-3.5" aria-hidden="true" />
            Generate forecast (Stage 4)
          </Button>
        }
      />

      {intelligenceLoading && forecastRuns.length === 0 ? (
        <div className="space-y-3">
          <LoadingSkeleton className="h-28 w-full" />
          <LoadingSkeleton className="h-28 w-full" />
        </div>
      ) : intelligenceError && forecastRuns.length === 0 ? (
        <ErrorState
          title="Unable to load forecasts"
          description={intelligenceError}
          onRetry={() => void loadIntelligenceData()}
        />
      ) : forecastRuns.length === 0 ? (
        <EmptyState
          title="No persisted forecast runs"
          description="Forecast generation is not yet available in Stage 2. When the Stage 4 ML forecasting engine runs, persisted predictions and confidence bounds will appear here."
          action={
            <div className="inline-flex items-center gap-1.5 text-xs text-text-secondary">
              <LineChart className="h-4 w-4 text-accent" aria-hidden="true" />
              <span>No fabricated predictions are displayed.</span>
            </div>
          }
        />
      ) : (
        <div className="space-y-4">
          {forecastRuns.map((run) => (
            <section
              key={run.id}
              className="rounded-lg border border-border bg-surface p-5 shadow-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold capitalize text-text-primary">
                    {run.forecast_type.replace(/_/g, ' ')} ({run.forecast_horizon} days)
                  </h2>
                  <p className="text-xs text-text-secondary">
                    Model {run.model_version} · Generated {formatShortDate(run.generated_at)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <FinancialStatusIndicator label={run.provenance} tone="warning" />
                  <FinancialStatusIndicator label={run.execution_status} tone="neutral" />
                </div>
              </div>
              {run.values.length > 0 && (
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-border text-text-secondary">
                      <tr>
                        <th className="py-2 pr-4">Date</th>
                        <th className="py-2 pr-4 text-right">Predicted</th>
                        <th className="py-2 pr-4 text-right">Lower Bound</th>
                        <th className="py-2 text-right">Upper Bound</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {run.values.map((v) => (
                        <tr key={v.id}>
                          <td className="py-2 pr-4 tabular-nums">
                            {formatShortDate(v.forecast_date)}
                          </td>
                          <td className="py-2 pr-4 text-right font-medium">
                            <FinancialValue
                              amountMinor={decimalStringToMinor(v.predicted_value)}
                              currency={user.preferredCurrency}
                            />
                          </td>
                          <td className="py-2 pr-4 text-right text-text-secondary">
                            <FinancialValue
                              amountMinor={decimalStringToMinor(v.lower_bound)}
                              currency={user.preferredCurrency}
                            />
                          </td>
                          <td className="py-2 text-right text-text-secondary">
                            <FinancialValue
                              amountMinor={decimalStringToMinor(v.upper_bound)}
                              currency={user.preferredCurrency}
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
