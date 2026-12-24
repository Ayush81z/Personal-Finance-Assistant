import { useEffect } from 'react';
import { FileText, Lock } from 'lucide-react';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { formatShortDate } from '@/lib/currency';

export function ReportsPage() {
  const {
    persistedReports,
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
        title="Financial Reports"
        description="Persisted financial reports from PostgreSQL. Report generation and PDF export are deferred."
        meta={<span>Report Generation · Deferred to Stage 5</span>}
        actions={
          <Button
            variant="secondary"
            size="md"
            disabled
            title="Report generation will be enabled in Stage 5."
          >
            <Lock className="h-3.5 w-3.5" aria-hidden="true" />
            Generate report (Stage 5)
          </Button>
        }
      />

      {intelligenceLoading && persistedReports.length === 0 ? (
        <LoadingSkeleton className="h-32 w-full" />
      ) : intelligenceError && persistedReports.length === 0 ? (
        <ErrorState
          title="Unable to load reports"
          description={intelligenceError}
          onRetry={() => void loadIntelligenceData()}
        />
      ) : persistedReports.length === 0 ? (
        <EmptyState
          title="No persisted financial reports"
          description="Generated financial reports will appear here once the Stage 5 reporting service is implemented. No fabricated reports or PDF exports are shown."
          action={
            <div className="inline-flex items-center gap-1.5 text-xs text-text-secondary">
              <FileText className="h-4 w-4 text-accent" aria-hidden="true" />
              <span>Read-only PostgreSQL view</span>
            </div>
          }
        />
      ) : (
        <div className="space-y-3">
          {persistedReports.map((rep) => (
            <section
              key={rep.id}
              className="rounded-lg border border-border bg-surface p-5 shadow-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-text-primary">{rep.report_name}</h2>
                  <p className="text-xs text-text-secondary">
                    {rep.report_type.replace(/_/g, ' ')} · {rep.period_start} to {rep.period_end} ·{' '}
                    {formatShortDate(rep.created_at)}
                  </p>
                </div>
                <FinancialStatusIndicator label={rep.generation_status} tone="neutral" />
              </div>
              {rep.selected_sections.length > 0 && (
                <p className="mt-2 text-xs text-text-secondary">
                  Sections: {rep.selected_sections.join(', ')}
                </p>
              )}
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
