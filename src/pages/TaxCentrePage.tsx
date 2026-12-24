import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, CheckCircle2, FileWarning, Upload } from 'lucide-react';
import { CalculationBreakdown } from '@/components/shared/DocumentAndCalc';
import { FinancialMetricCard } from '@/components/shared/FinancialMetricCard';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import type { DocumentCategory } from '@/types/financial';

export function TaxCentrePage() {
  const {
    financialYear,
    taxEstimate,
    taxDeductions,
    documents,
    verifyTaxDeduction,
  } = useFinancialStore();
  const { pushToast } = useToast();
  const navigate = useNavigate();

  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadCategory, setUploadCategory] = useState<DocumentCategory>('form_16');

  const verifiedDeductionsTotal = useMemo(
    () =>
      taxDeductions
        .filter((d) => d.status === 'verified')
        .reduce((s, d) => s + d.claimedAmountMinor, 0),
    [taxDeductions],
  );

  const potentialDeductionsTotal = useMemo(
    () =>
      taxDeductions
        .filter((d) => d.status === 'potential')
        .reduce((s, d) => s + (d.maxLimitMinor - d.claimedAmountMinor), 0),
    [taxDeductions],
  );

  const reserveShortage = Math.max(
    0,
    taxEstimate.targetTaxReserveMinor - taxEstimate.currentTaxReserveMinor,
  );
  const reserveProgressPct = Math.min(
    100,
    Math.round((taxEstimate.currentTaxReserveMinor / taxEstimate.targetTaxReserveMinor) * 100),
  );

  const taxDocuments = useMemo(
    () =>
      documents.filter(
        (d) =>
          d.category === 'form_16' ||
          d.category === 'payslip' ||
          d.category === 'receipt_invoice' ||
          d.status === 'missing',
      ),
    [documents],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Tax Centre"
        description={`Illustrative Indian tax planning workspace for ${financialYear} (INR). Does not replace a registered tax professional.`}
        meta={
          <>
            <FinancialStatusIndicator label="Illustrative Rules · Stage 1" tone="warning" />
            <span aria-hidden="true">·</span>
            <span>Rule version: {taxEstimate.ruleVersion}</span>
          </>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() =>
                navigate('/ai-assistant', {
                  state: { initialPrompt: 'How much tax do I still need to pay?' },
                })
              }
            >
              Ask AI Assistant
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() =>
                navigate('/content-studio', {
                  state: { templateType: 'tds_request_email' },
                })
              }
            >
              Draft TDS request
            </Button>
            <Button
              variant="primary"
              size="md"
              onClick={() => {
                setUploadCategory('form_16');
                setUploadOpen(true);
              }}
            >
              <Upload className="h-4 w-4" aria-hidden="true" />
              Upload tax document
            </Button>
          </div>
        }
      />

      {/* Primary Tax KPIs */}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <FinancialMetricCard
          label="Estimated Taxable Income"
          amountMinor={taxEstimate.estimatedTaxableIncomeMinor}
          provenance="simulated"
          footnote="Annualised gross less verified deductions"
        />
        <FinancialMetricCard
          label="Estimated Annual Liability"
          amountMinor={taxEstimate.estimatedAnnualLiabilityMinor}
          provenance="simulated"
          footnote="Illustrative slab + 4% cess"
        />
        <FinancialMetricCard
          label="TDS & Tax Paid YTD"
          amountMinor={taxEstimate.taxWithheldMinor}
          provenance="observed"
          footnote="From payslips & client TDS"
        />
        <FinancialMetricCard
          label="Remaining Tax Payable"
          amountMinor={taxEstimate.outstandingObligationMinor}
          provenance="simulated"
          footnote="Due via advance tax / self-assessment"
        />
        <FinancialMetricCard
          label="Current Tax Reserve"
          amountMinor={taxEstimate.currentTaxReserveMinor}
          provenance="observed"
          footnote={`Shortfall: ₹${(reserveShortage / 100).toLocaleString('en-IN')}`}
        />
      </section>

      {/* Calculation Breakdown + Regime Comparison */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <CalculationBreakdown
            title={`Tax Calculation Breakdown (${financialYear} · Illustrative)`}
            items={[
              {
                label: 'Annualised Gross Income (Salary + Freelance + Interest)',
                amountMinor: 282750000,
              },
              {
                label: 'Verified Deductions (Standard + Section 80C YTD)',
                amountMinor: -verifiedDeductionsTotal,
                emphasis: 'deduction',
              },
              {
                label: 'Estimated Taxable Income',
                amountMinor: taxEstimate.estimatedTaxableIncomeMinor,
                emphasis: 'total',
              },
              {
                label: 'Illustrative Slab Tax + 4% Health & Education Cess',
                amountMinor: taxEstimate.estimatedAnnualLiabilityMinor,
              },
              {
                label: 'Less: TDS & Tax Already Withheld YTD',
                amountMinor: -taxEstimate.taxWithheldMinor,
                emphasis: 'deduction',
              },
              {
                label: 'Estimated Remaining Tax Payable',
                amountMinor: taxEstimate.outstandingObligationMinor,
                emphasis: 'total',
              },
            ]}
            footnote="All tax figures are illustrative for Stage 1 UX. Verified against authoritative Indian tax sources before deterministic engine release."
          />
        </div>

        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-6">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-text-primary">
                Illustrative Tax Regime Comparison
              </h2>
              <p className="text-xs text-text-secondary">
                Side-by-side estimate based on currently verified vs potential deductions
              </p>
            </div>
            <FinancialStatusIndicator label="Illustrative" tone="warning" />
          </div>

          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div className="rounded-md border border-border bg-bg/60 p-4">
              <p className="text-xs font-semibold text-text-primary">New Tax Regime (Default)</p>
              <FinancialValue
                amountMinor={56800000}
                className="mt-2 block text-xl font-semibold"
              />
              <p className="mt-1 text-xs text-text-secondary">
                Lower slab rates; standard deduction only.
              </p>
            </div>
            <div className="rounded-md border border-accent/30 bg-accent-subtle/30 p-4">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold text-text-primary">Old Tax Regime</p>
                <FinancialStatusIndicator label="Conditional" tone="accent" />
              </div>
              <FinancialValue
                amountMinor={55200000}
                className="mt-2 block text-xl font-semibold text-accent"
              />
              <p className="mt-1 text-xs text-text-secondary">
                Beneficial only if ₹{((potentialDeductionsTotal) / 100).toLocaleString('en-IN')} in potential deductions are verified.
              </p>
            </div>
          </div>

          {/* Tax Reserve Progress */}
          <div className="mt-5 border-t border-border pt-4">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-text-primary">
                Tax Reserve Progress (Target: 15 Mar 2027)
              </span>
              <span className="tabular-nums text-text-secondary">{reserveProgressPct}% funded</span>
            </div>
            <div
              role="progressbar"
              aria-valuenow={reserveProgressPct}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label="Tax reserve progress"
              className="mt-2 h-2 w-full overflow-hidden rounded-full bg-surface-subtle"
            >
              <div
                className="h-full rounded-full bg-accent"
                style={{ width: `${reserveProgressPct}%` }}
              />
            </div>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="text-text-secondary">
                Shortfall: <FinancialValue amountMinor={reserveShortage} className="font-semibold text-warning" />
              </span>
              <Button
                variant="primary"
                size="sm"
                onClick={() =>
                  navigate('/scenario-lab', {
                    state: {
                      preset: {
                        problemTitle: 'Close ₹45,000 Q4 Advance Tax Reserve Shortfall & Review 80C/80D',
                        discretionaryDeltaMinor: -1000000,
                        taxReserveAllocationMinor: 2000000,
                        minCashReserveMinor: 60000000,
                      },
                    },
                  })
                }
              >
                <span>Explore solutions</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </div>
          </div>
        </section>
      </div>

      {/* Deductions Review + Missing Tax Documents */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-7">
          <h2 className="text-base font-semibold text-text-primary">
            Deductions: Verified vs Potential Candidates
          </h2>
          <p className="mt-0.5 text-xs text-text-secondary">
            Potential deductions are not treated as legally verified until supporting documents are confirmed.
          </p>
          <ul className="mt-4 divide-y divide-border text-xs">
            {taxDeductions.map((ded) => (
              <li key={ded.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-text-primary">{ded.section}</span>
                    <FinancialStatusIndicator
                      label={ded.status === 'verified' ? 'Verified' : 'Potential'}
                      tone={ded.status === 'verified' ? 'positive' : 'warning'}
                    />
                  </div>
                  <p className="mt-0.5 font-medium text-text-primary">{ded.title}</p>
                  <p className="text-text-secondary">{ded.evidenceLabel}</p>
                </div>
                <div className="flex items-center gap-3">
                  <div className="text-right">
                    <FinancialValue amountMinor={ded.claimedAmountMinor} className="font-semibold" />
                    <p className="text-[11px] text-text-secondary">
                      Max <FinancialValue amountMinor={ded.maxLimitMinor} />
                    </p>
                  </div>
                  {ded.status === 'potential' && (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        verifyTaxDeduction(ded.id);
                        pushToast({
                          title: 'Deduction marked verified (illustrative)',
                          description: `${ded.section} updated in Tax Centre.`,
                          tone: 'positive',
                        });
                      }}
                    >
                      Mark verified
                    </Button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-5">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-text-primary">
                Tax Documents & Deadlines
              </h2>
              <p className="text-xs text-text-secondary">
                Upload Form 16, Form 16A, payslips, or insurance receipts
              </p>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setUploadCategory('form_16');
                setUploadOpen(true);
              }}
            >
              <Upload className="h-3.5 w-3.5" aria-hidden="true" />
              Upload
            </Button>
          </div>

          <ul className="mt-4 divide-y divide-border text-xs">
            {taxDocuments.map((doc) => (
              <li key={doc.id} className="flex items-center justify-between gap-2 py-2.5">
                <div className="flex items-start gap-2">
                  {doc.status === 'missing' ? (
                    <FileWarning className="mt-0.5 h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
                  ) : (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-positive" aria-hidden="true" />
                  )}
                  <div>
                    <p className="font-medium text-text-primary">{doc.title}</p>
                    <p className="text-text-secondary">{doc.sourceName}</p>
                  </div>
                </div>
                <FinancialStatusIndicator
                  label={doc.status === 'missing' ? 'Missing' : 'Verified'}
                  tone={doc.status === 'missing' ? 'warning' : 'positive'}
                />
              </li>
            ))}
          </ul>

          <div className="mt-4 rounded-md border border-border bg-bg p-3 text-xs">
            <p className="font-semibold text-text-primary">Upcoming Tax Deadlines</p>
            <ul className="mt-1.5 space-y-1 text-text-secondary">
              <li>15 Mar 2027 — Q4 Advance Tax (100% cumulative)</li>
              <li>31 Jul 2027 — FY 2026-27 Income Tax Return filing</li>
            </ul>
          </div>
        </section>
      </div>

      <FinancialDocumentUploadDrawer
        open={uploadOpen}
        onOpenChange={setUploadOpen}
        entryPoint="income-expenses"
        defaultCategory={uploadCategory}
      />
    </div>
  );
}
