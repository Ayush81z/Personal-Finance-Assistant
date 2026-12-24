import { useEffect, useState } from 'react';
import { Lock, Upload } from 'lucide-react';
import { decimalStringToMinor } from '@/api/mappers';
import { FinancialMetricCard } from '@/components/shared/FinancialMetricCard';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import { formatShortDate } from '@/lib/currency';

export function TaxCentrePage() {
  const {
    user,
    financialYear,
    taxAssessments,
    taxReserves,
    intelligenceLoading,
    intelligenceError,
    loadIntelligenceData,
  } = useFinancialStore();
  const [uploadOpen, setUploadOpen] = useState(false);

  useEffect(() => {
    void loadIntelligenceData();
  }, [loadIntelligenceData]);

  const activeAssessment =
    taxAssessments.find((a) => a.financial_year === financialYear) ?? taxAssessments[0] ?? null;
  const activeReserve =
    taxReserves.find((r) => r.financial_year === financialYear) ?? taxReserves[0] ?? null;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Tax Centre"
        description="Persisted tax assessments and tax reserve tracking for Indian financial years."
        meta={<span>{financialYear} · Deterministic Tax Rule Engine deferred to Stage 4</span>}
        actions={
          <>
            <Button variant="secondary" size="md" onClick={() => setUploadOpen(true)}>
              <Upload className="h-4 w-4" aria-hidden="true" />
              Upload tax documents
            </Button>
            <Button
              variant="secondary"
              size="md"
              disabled
              title="Tax calculation engine will be enabled in Stage 4."
            >
              <Lock className="h-3.5 w-3.5" aria-hidden="true" />
              Recalculate tax (Stage 4)
            </Button>
          </>
        }
      />

      {intelligenceLoading && taxAssessments.length === 0 && taxReserves.length === 0 ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <LoadingSkeleton className="h-28" />
          <LoadingSkeleton className="h-28" />
          <LoadingSkeleton className="h-28" />
          <LoadingSkeleton className="h-28" />
        </div>
      ) : intelligenceError && taxAssessments.length === 0 ? (
        <ErrorState
          title="Unable to load tax records"
          description={intelligenceError}
          onRetry={() => void loadIntelligenceData()}
        />
      ) : !activeAssessment && !activeReserve ? (
        <EmptyState
          title="No persisted tax assessment or reserve found"
          description="The deterministic Indian tax rule engine is scheduled for Stage 4. Missing tax assessments are never treated as zero tax liability."
        />
      ) : (
        <>
          {activeAssessment && (
            <section className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-semibold text-text-primary">
                  Tax Assessment ({activeAssessment.financial_year} · {activeAssessment.tax_regime})
                </h2>
                <div className="flex items-center gap-2">
                  <FinancialStatusIndicator
                    label={activeAssessment.calculation_status}
                    tone="warning"
                  />
                  <span className="text-xs text-text-secondary">
                    Rule {activeAssessment.rule_version} ·{' '}
                    {formatShortDate(activeAssessment.calculated_at)}
                  </span>
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <FinancialMetricCard
                  label="Gross Income"
                  amountMinor={decimalStringToMinor(activeAssessment.gross_income)}
                  provenance="simulated"
                />
                <FinancialMetricCard
                  label="Taxable Income"
                  amountMinor={decimalStringToMinor(activeAssessment.taxable_income)}
                  provenance="simulated"
                  footnote={`Deductions: ₹${(
                    decimalStringToMinor(activeAssessment.eligible_deductions) / 100
                  ).toLocaleString('en-IN')}`}
                />
                <FinancialMetricCard
                  label="Estimated Tax"
                  amountMinor={decimalStringToMinor(activeAssessment.estimated_tax)}
                  provenance="simulated"
                />
                <FinancialMetricCard
                  label="Recorded TDS & Advance Tax"
                  amountMinor={
                    decimalStringToMinor(activeAssessment.recorded_tds) +
                    decimalStringToMinor(activeAssessment.advance_tax_paid)
                  }
                  provenance="observed"
                />
              </div>
            </section>
          )}

          {activeReserve && (
            <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-text-primary">
                    Tax Reserve ({activeReserve.financial_year})
                  </h2>
                  <p className="text-xs text-text-secondary">
                    Target date {formatShortDate(activeReserve.target_date)}
                  </p>
                </div>
                <FinancialStatusIndicator label={activeReserve.status} tone="accent" />
              </div>
              <div className="mt-4 grid gap-4 sm:grid-cols-3 text-xs">
                <div className="rounded-md border border-border bg-bg p-3">
                  <p className="text-text-secondary">Target Reserve</p>
                  <p className="mt-1 text-base font-semibold">
                    <FinancialValue
                      amountMinor={decimalStringToMinor(activeReserve.target_amount)}
                      currency={user.preferredCurrency}
                    />
                  </p>
                </div>
                <div className="rounded-md border border-border bg-bg p-3">
                  <p className="text-text-secondary">Funded Amount</p>
                  <p className="mt-1 text-base font-semibold text-positive">
                    <FinancialValue
                      amountMinor={decimalStringToMinor(activeReserve.funded_amount)}
                      currency={user.preferredCurrency}
                    />
                  </p>
                </div>
                <div className="rounded-md border border-border bg-bg p-3">
                  <p className="text-text-secondary">Remaining Shortfall</p>
                  <p className="mt-1 text-base font-semibold text-warning">
                    <FinancialValue
                      amountMinor={decimalStringToMinor(activeReserve.remaining_shortfall)}
                      currency={user.preferredCurrency}
                    />
                  </p>
                </div>
              </div>
            </section>
          )}
        </>
      )}

      <FinancialDocumentUploadDrawer
        open={uploadOpen}
        onOpenChange={setUploadOpen}
        entryPoint="income-expenses"
        defaultCategory="form_16"
      />
    </div>
  );
}
