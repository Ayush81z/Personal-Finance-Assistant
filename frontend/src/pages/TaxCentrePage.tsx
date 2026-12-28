import { useCallback, useState } from 'react';
import { Calculator, ChevronDown, ChevronUp, Info } from 'lucide-react';
import { formatApiErrorMessage } from '@/api/errors';
import { compareTaxRegimes } from '@/api/forecast.api';
import type {
  TaxCalculationRequest,
  TaxCalculationResponse,
  TaxRegimeComparisonResponse,
} from '@/api/types';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';

// ── helpers ────────────────────────────────────────────────────────────────

function fmt(v: number) {
  return `₹${Math.round(v).toLocaleString('en-IN')}`;
}

function InputField({
  label, value, onChange, min = 0, hint,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  min?: number;
  hint?: string;
}) {
  return (
    <div>
      <label className="mb-1 block text-xs font-medium text-text-secondary">{label}</label>
      <input
        type="number"
        min={min}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
      />
      {hint && <p className="mt-0.5 text-[11px] text-text-secondary">{hint}</p>}
    </div>
  );
}

// ── TaxResultPanel ─────────────────────────────────────────────────────────

function TaxResultPanel({ result, highlighted }: { result: TaxCalculationResponse; highlighted?: boolean }) {
  const [showSlabs, setShowSlabs] = useState(false);
  const ring = highlighted ? 'border-positive/40 bg-positive/5 ring-1 ring-positive/30' : 'border-border bg-surface';

  return (
    <div className={`rounded-lg border p-5 shadow-xs ${ring}`}>
      <div className="mb-4 flex items-center justify-between">
        <div>
          <p className="text-xs text-text-secondary">{result.financial_year}</p>
          <p className="text-base font-bold capitalize text-text-primary">{result.regime} Regime</p>
        </div>
        {highlighted && <FinancialStatusIndicator label="Recommended" tone="positive" />}
      </div>

      <dl className="divide-y divide-border text-xs">
        {[
          ['Gross Total Income', fmt(result.gross_total_income), ''],
          ['Standard Deduction', `− ${fmt(result.standard_deduction)}`, 'text-text-secondary'],
          ['Chapter VI-A / Other Deductions', `− ${fmt(result.total_deductions - result.standard_deduction)}`, 'text-text-secondary'],
          ['Taxable Income', fmt(result.taxable_income), 'font-semibold'],
          ['Tax on Slabs', fmt(result.tax_before_rebate), ''],
          ['Rebate u/s 87A', `− ${fmt(result.rebate_87a)}`, 'text-positive'],
          ['Tax After Rebate', fmt(result.tax_after_rebate), ''],
          ['Surcharge', fmt(result.surcharge), ''],
          ['Health & Education Cess (4%)', fmt(result.health_education_cess), ''],
          ['Total Tax Liability', fmt(result.total_tax_liability), 'font-semibold text-negative'],
          ['TDS Deducted', `− ${fmt(result.tds_already_deducted)}`, 'text-positive'],
          ['Advance Tax Paid', `− ${fmt(result.advance_tax_paid)}`, 'text-positive'],
          ['Net Tax Payable', fmt(result.net_tax_payable), 'font-bold text-lg text-text-primary'],
        ].map(([label, value, cls]) => (
          <div key={label as string} className="flex items-center justify-between py-2">
            <dt className="text-text-secondary">{label}</dt>
            <dd className={`tabular-nums ${cls}`}>{value}</dd>
          </div>
        ))}
      </dl>

      <button
        type="button"
        onClick={() => setShowSlabs((p) => !p)}
        className="mt-3 flex items-center gap-1 text-[11px] text-accent hover:underline"
      >
        {showSlabs ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
        {showSlabs ? 'Hide' : 'Show'} slab breakdown
      </button>

      {showSlabs && (
        <table className="mt-2 w-full text-[11px]">
          <thead>
            <tr className="border-b border-border text-left text-text-secondary">
              <th className="pb-1 pr-3 font-medium">Slab</th>
              <th className="pb-1 pr-3 text-right font-medium">Rate</th>
              <th className="pb-1 text-right font-medium">Tax</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {result.slabs.filter(s => s.tax_on_slab > 0).map((s, i) => (
              <tr key={i}>
                <td className="py-1 pr-3 tabular-nums">
                  {fmt(s.from_amount)} – {s.to_amount ? fmt(s.to_amount) : '∞'}
                </td>
                <td className="py-1 pr-3 text-right">{s.rate_pct}%</td>
                <td className="py-1 text-right tabular-nums">{fmt(s.tax_on_slab)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <p className="mt-4 rounded-md bg-surface-subtle/60 px-3 py-2 text-[11px] text-text-secondary">
        <Info className="mr-1 inline h-3 w-3" aria-hidden="true" />
        {result.estimate_note}
      </p>
      <p className="mt-1 text-[10px] text-text-secondary">Rules: {result.rule_version}</p>
    </div>
  );
}

// ── Page ────────────────────────────────────────────────────────────────────

const CURRENT_FY = 'FY2026-27';

export function TaxCentrePage() {
  const [fy, setFy] = useState(CURRENT_FY);
  const [grossSalary, setGrossSalary] = useState(0);
  const [otherIncome, setOtherIncome] = useState(0);
  const [tds, setTds] = useState(0);
  const [advanceTax, setAdvanceTax] = useState(0);
  const [age, setAge] = useState(30);
  const [sec80c, setSec80c] = useState(0);
  const [sec80d, setSec80d] = useState(0);
  const [sec80ccd, setSec80ccd] = useState(0);
  const [hra, setHra] = useState(0);
  const [otherDed, setOtherDed] = useState(0);
  const [showDeductions, setShowDeductions] = useState(false);

  const [comparison, setComparison] = useState<TaxRegimeComparisonResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const buildRequest = (): TaxCalculationRequest => ({
    financial_year: fy,
    gross_salary_income: grossSalary,
    other_income: otherIncome,
    tds_already_deducted: tds,
    advance_tax_paid: advanceTax,
    age,
    deductions: {
      section_80c: sec80c,
      section_80d: sec80d,
      section_80ccd_1b: sec80ccd,
      hra_exempt: hra,
      other_deductions: otherDed,
    },
  });

  const handleCalculate = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await compareTaxRegimes(buildRequest());
      setComparison(result);
    } catch (err) {
      setError(formatApiErrorMessage(err, 'Tax calculation failed.'));
    } finally {
      setLoading(false);
    }
  }, [fy, grossSalary, otherIncome, tds, advanceTax, age, sec80c, sec80d, sec80ccd, hra, otherDed]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Tax Centre"
        description="Deterministic Indian personal income tax calculator. Versioned rules — no AI-generated tax figures."
        meta={<span className="text-xs text-text-secondary">Supports {CURRENT_FY} and FY2025-26 · Old & New regimes</span>}
        actions={
          <Button variant="primary" size="md" onClick={() => void handleCalculate()} disabled={loading}>
            <Calculator className="h-4 w-4" aria-hidden="true" />
            {loading ? 'Calculating…' : 'Calculate Tax'}
          </Button>
        }
      />

      {/* Input form */}
      <div className="rounded-lg border border-border bg-surface p-5 shadow-xs">
        <div className="mb-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-text-secondary">Financial Year</label>
            <select
              value={fy}
              onChange={(e) => setFy(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            >
              <option value="FY2026-27">FY 2026-27</option>
              <option value="FY2025-26">FY 2025-26</option>
            </select>
          </div>
          <InputField label="Gross Annual Salary (₹)" value={grossSalary} onChange={setGrossSalary} hint="Total CTC or gross salary before TDS" />
          <InputField label="Other Income (₹)" value={otherIncome} onChange={setOtherIncome} hint="Interest, rent, freelance etc." />
          <InputField label="TDS Deducted (₹)" value={tds} onChange={setTds} hint="Employer TDS + bank TDS" />
          <InputField label="Advance Tax Paid (₹)" value={advanceTax} onChange={setAdvanceTax} />
          <InputField label="Age" value={age} onChange={setAge} min={0} hint="Affects senior citizen slabs" />
        </div>

        <button
          type="button"
          onClick={() => setShowDeductions((p) => !p)}
          className="flex items-center gap-1.5 text-xs text-accent hover:underline"
        >
          {showDeductions ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          {showDeductions ? 'Hide' : 'Add'} deductions (old regime)
        </button>

        {showDeductions && (
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3 border-t border-border pt-4">
            <InputField label="Section 80C (₹)" value={sec80c} onChange={setSec80c} hint="ELSS, PPF, LIC, EPF — max ₹1.5L" />
            <InputField label="Section 80D (₹)" value={sec80d} onChange={setSec80d} hint="Health insurance — max ₹25k self" />
            <InputField label="Section 80CCD(1B) NPS (₹)" value={sec80ccd} onChange={setSec80ccd} hint="Additional NPS — max ₹50k" />
            <InputField label="HRA Exemption (₹)" value={hra} onChange={setHra} />
            <InputField label="Other Deductions (₹)" value={otherDed} onChange={setOtherDed} />
          </div>
        )}
      </div>

      {error && <ErrorState title="Calculation error" description={error} onRetry={() => void handleCalculate()} />}

      {loading && !comparison && (
        <div className="grid gap-4 lg:grid-cols-2">
          <LoadingSkeleton className="h-96" />
          <LoadingSkeleton className="h-96" />
        </div>
      )}

      {comparison && (
        <>
          {/* Recommendation banner */}
          <div className={`rounded-lg border p-4 text-sm ${
            comparison.tax_saving > 0
              ? 'border-positive/30 bg-positive/5 text-positive'
              : 'border-border bg-surface text-text-secondary'
          }`}>
            <span className="font-semibold capitalize">{comparison.recommended_regime} regime recommended</span>
            {comparison.tax_saving > 0 && (
              <span> — saves {fmt(comparison.tax_saving)} compared to the alternative regime.</span>
            )}
            <p className="mt-1 text-xs opacity-80">{comparison.recommendation_reason}</p>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <TaxResultPanel
              result={comparison.new_regime}
              highlighted={comparison.recommended_regime === 'new'}
            />
            <TaxResultPanel
              result={comparison.old_regime}
              highlighted={comparison.recommended_regime === 'old'}
            />
          </div>
        </>
      )}
    </div>
  );
}
