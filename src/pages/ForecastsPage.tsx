import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, ArrowRight, Info } from 'lucide-react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ChartContainer } from '@/components/shared/ChartContainer';
import { Drawer } from '@/components/shared/Dialog';
import { FinancialMetricCard } from '@/components/shared/FinancialMetricCard';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { PeriodSelector, type PeriodOption } from '@/components/shared/PeriodSelector';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { formatCurrency, formatShortDate } from '@/lib/currency';

type HorizonKey = '30' | '90' | '180';

const HORIZON_OPTIONS: PeriodOption<HorizonKey>[] = [
  { value: '30', label: '30 days' },
  { value: '90', label: '90 days' },
  { value: '180', label: '180 days' },
];

export function ForecastsPage() {
  const { snapshots, twinPosition, recurringCommitments, forecastRisks } = useFinancialStore();
  const [horizon, setHorizon] = useState<HorizonKey>('90');
  const [modelOpen, setModelOpen] = useState(false);
  const navigate = useNavigate();

  const horizonMonths = horizon === '30' ? 1 : horizon === '90' ? 3 : 6;

  const summary = useMemo(() => {
    const projectedIncomeMinor = 23200000 * horizonMonths; // ~₹2,32,000/mo illustrative
    const projectedExpenditureMinor = 9400000 * horizonMonths; // ~₹94,000/mo illustrative
    const projectedNet = projectedIncomeMinor - projectedExpenditureMinor;
    const projectedAvailableCashMinor = twinPosition.availableCash + projectedNet - 4500000;
    const totalShortfallsMinor = forecastRisks.reduce(
      (s, r) => s + Math.abs(r.estimatedImpactMinor),
      0,
    );

    return {
      projectedIncomeMinor,
      projectedExpenditureMinor,
      projectedAvailableCashMinor,
      totalShortfallsMinor,
    };
  }, [horizonMonths, twinPosition.availableCash, forecastRisks]);

  const chartData = useMemo(() => {
    const historical = snapshots.slice(-5).map((s) => ({
      label: s.periodLabel.replace(' 2026', ''),
      actualIncome: s.incomeMinor / 100,
      actualSpend: s.expenditureMinor / 100,
      forecastIncome: null as number | null,
      forecastSpend: null as number | null,
      bandRange: null as [number, number] | null,
    }));

    const last = snapshots[snapshots.length - 1]!;
    // Bridge point so dashed forecast connects cleanly to Dec 2026
    historical[historical.length - 1] = {
      ...historical[historical.length - 1]!,
      forecastIncome: last.incomeMinor / 100,
      forecastSpend: last.expenditureMinor / 100,
      bandRange: [(last.incomeMinor * 0.96) / 100, (last.incomeMinor * 1.04) / 100],
    };

    const futureLabels = ['Jan 27', 'Feb 27', 'Mar 27', 'Apr 27', 'May 27', 'Jun 27'].slice(
      0,
      horizonMonths,
    );
    const future = futureLabels.map((lbl, idx) => {
      const baseInc = 232000 + idx * 2500;
      const baseSpend = idx === 2 ? 112000 : 94000 + idx * 1500; // Mar tax/end-of-FY bump
      const spread = 12000 + idx * 4500;
      return {
        label: lbl,
        actualIncome: null,
        actualSpend: null,
        forecastIncome: baseInc,
        forecastSpend: baseSpend,
        bandRange: [baseInc - spread, baseInc + spread] as [number, number],
      };
    });

    return [...historical, ...future];
  }, [snapshots, horizonMonths]);

  const upcomingEvents = useMemo(
    () => [
      {
        id: 'ev_sal',
        title: 'Expected Employment Salary — FinTech Systems',
        date: '2026-12-31',
        amountMinor: 16500000,
        kind: 'Inflow',
      },
      ...recurringCommitments
        .filter((c) => c.active)
        .slice(0, 3)
        .map((c) => ({
          id: c.id,
          title: c.title,
          date: c.nextDueDate,
          amountMinor: -c.amountMinor,
          kind: 'Outflow',
        })),
      {
        id: 'ev_tax',
        title: 'Q4 Advance Tax Instalment (Target)',
        date: '2027-03-15',
        amountMinor: -4500000,
        kind: 'Tax Obligation',
      },
    ],
    [recurringCommitments],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Financial Forecasts"
        description="Simulated short- and medium-term cash-flow projections, upcoming events, and early risk detection."
        meta={
          <>
            <FinancialStatusIndicator label="Simulated Regression Outputs" tone="warning" />
            <span aria-hidden="true">·</span>
            <span>No live ML model running in Stage 1</span>
          </>
        }
        actions={
          <>
            <PeriodSelector
              value={horizon}
              options={HORIZON_OPTIONS}
              onChange={setHorizon}
              ariaLabel="Forecast horizon"
            />
            <Button variant="secondary" size="sm" onClick={() => setModelOpen(true)}>
              <Info className="h-3.5 w-3.5" aria-hidden="true" />
              Model metadata
            </Button>
          </>
        }
      />

      {/* Forecast Summary KPIs */}
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <FinancialMetricCard
          label={`Projected Income (${horizon}d)`}
          amountMinor={summary.projectedIncomeMinor}
          provenance="simulated"
          footnote="Based on salary + freelance baseline"
        />
        <FinancialMetricCard
          label={`Projected Expenditure (${horizon}d)`}
          amountMinor={summary.projectedExpenditureMinor}
          provenance="simulated"
          footnote="Includes recurring commitments"
        />
        <FinancialMetricCard
          label={`Projected Available Cash (${horizon}d)`}
          amountMinor={summary.projectedAvailableCashMinor}
          provenance="simulated"
          footnote="After Q4 tax reserve allocation"
        />
        <FinancialMetricCard
          label="Identified Shortfall Exposure"
          amountMinor={summary.totalShortfallsMinor}
          provenance="simulated"
          footnote={`${forecastRisks.length} pressure points flagged`}
        />
      </section>

      {/* Unified Historical + Forecasted Chart */}
      <ChartContainer
        title="Historical vs Forecasted Cash Flow"
        subtitle="Solid lines show observed ledger totals; dashed lines and shaded band show simulated projections."
        footer={
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-4">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-0.5 w-4 bg-accent" aria-hidden="true" />
                Observed Income
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-0.5 w-4 border-t-2 border-dashed border-accent" aria-hidden="true" />
                Simulated Income Forecast
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-0.5 w-4 border-t-2 border-dashed border-[#667085]" aria-hidden="true" />
                Simulated Expenditure Forecast
              </span>
            </div>
            <span>Forecast anchor: Dec 2026</span>
          </div>
        }
      >
        <div className="h-[290px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData} margin={{ top: 10, right: 12, left: 4, bottom: 0 }}>
              <CartesianGrid stroke="#E4E7EC" strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="label" tick={{ fill: '#667085', fontSize: 12 }} tickLine={false} />
              <YAxis
                tick={{ fill: '#667085', fontSize: 12 }}
                axisLine={false}
                tickLine={false}
                width={64}
                tickFormatter={(v: number) =>
                  formatCurrency(Math.round(v * 100), 'INR', { compact: true })
                }
              />
              <RechartsTooltip
                contentStyle={{
                  backgroundColor: '#FFFFFF',
                  borderColor: '#E4E7EC',
                  borderRadius: '8px',
                  fontSize: '12px',
                }}
                formatter={(val: unknown, name: string) => {
                  if (Array.isArray(val)) {
                    return [
                      `${formatCurrency(Math.round(Number(val[0]) * 100), 'INR')} – ${formatCurrency(Math.round(Number(val[1]) * 100), 'INR')}`,
                      'Uncertainty range',
                    ];
                  }
                  return [formatCurrency(Math.round(Number(val) * 100), 'INR'), name];
                }}
              />
              <ReferenceLine
                x="Dec"
                stroke="#D0D5DD"
                strokeDasharray="4 4"
                label={{ value: 'Forecast starts', position: 'top', fill: '#667085', fontSize: 11 }}
              />
              <Area
                type="monotone"
                dataKey="bandRange"
                stroke="none"
                fill="#176B5B"
                fillOpacity={0.1}
                name="Uncertainty range"
              />
              <Line
                type="monotone"
                dataKey="actualIncome"
                name="Observed Income"
                stroke="#176B5B"
                strokeWidth={2}
                dot={{ r: 3 }}
                connectNulls={false}
              />
              <Line
                type="monotone"
                dataKey="actualSpend"
                name="Observed Expenditure"
                stroke="#667085"
                strokeWidth={2}
                dot={{ r: 3 }}
                connectNulls={false}
              />
              <Line
                type="monotone"
                dataKey="forecastIncome"
                name="Simulated Income"
                stroke="#176B5B"
                strokeWidth={2}
                strokeDasharray="5 5"
                dot={{ r: 3 }}
              />
              <Line
                type="monotone"
                dataKey="forecastSpend"
                name="Simulated Expenditure"
                stroke="#667085"
                strokeWidth={2}
                strokeDasharray="5 5"
                dot={{ r: 3 }}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </ChartContainer>

      {/* Financial Risks + Upcoming Events */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section className="space-y-3 lg:col-span-7">
          <div>
            <h2 className="text-base font-semibold text-text-primary">
              Identified Financial Risks & Pressure Points
            </h2>
            <p className="text-xs text-text-secondary">
              Anticipated liquidity and obligation risks with direct Scenario Lab exploration
            </p>
          </div>
          <div className="space-y-3">
            {forecastRisks.map((risk) => (
              <div
                key={risk.id}
                className="rounded-lg border border-border bg-surface p-4 shadow-xs"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex items-start gap-2.5">
                    <AlertTriangle
                      className={`mt-0.5 h-4 w-4 shrink-0 ${
                        risk.severity === 'negative' ? 'text-negative' : 'text-warning'
                      }`}
                      aria-hidden="true"
                    />
                    <div>
                      <h3 className="text-sm font-semibold text-text-primary">{risk.title}</h3>
                      <p className="text-xs text-text-secondary">
                        Expected: {risk.expectedTiming}
                      </p>
                    </div>
                  </div>
                  <div className="text-right">
                    <FinancialValue
                      amountMinor={risk.estimatedImpactMinor}
                      className="text-sm font-semibold text-negative"
                    />
                    <p className="text-[11px] text-text-secondary">Estimated impact</p>
                  </div>
                </div>

                <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-text-secondary">
                  {risk.contributingFactors.map((f) => (
                    <li key={f}>{f}</li>
                  ))}
                </ul>

                <div className="mt-3 flex justify-end border-t border-border pt-3">
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() =>
                      navigate('/scenario-lab', { state: { preset: risk.scenarioPreset } })
                    }
                  >
                    <span>Explore solutions</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-5">
          <h2 className="text-base font-semibold text-text-primary">Upcoming Financial Events</h2>
          <p className="mt-0.5 text-xs text-text-secondary">
            Scheduled inflows, recurring commitments, and tax deadlines
          </p>
          <ul className="mt-4 divide-y divide-border text-xs">
            {upcomingEvents.map((ev) => (
              <li key={ev.id} className="flex items-center justify-between gap-3 py-2.5">
                <div>
                  <p className="font-medium text-text-primary">{ev.title}</p>
                  <p className="text-text-secondary">
                    {formatShortDate(ev.date)} · {ev.kind}
                  </p>
                </div>
                <FinancialValue
                  amountMinor={ev.amountMinor}
                  showSign={ev.amountMinor > 0}
                  className={ev.amountMinor > 0 ? 'font-semibold text-positive' : 'font-semibold'}
                />
              </li>
            ))}
          </ul>
        </section>
      </div>

      {/* Model Metadata Drawer */}
      <Drawer
        open={modelOpen}
        onOpenChange={setModelOpen}
        title="Forecasting Model Metadata (Illustrative)"
        description="Stage 1 simulated regression specification; no live ML training or inference is running."
      >
        <dl className="divide-y divide-border text-xs">
          <div className="py-2.5">
            <dt className="text-text-secondary">Target architecture</dt>
            <dd className="mt-0.5 font-medium text-text-primary">
              XGBoost Regressor vs Seasonal Baseline (MLflow tracked)
            </dd>
          </div>
          <div className="py-2.5">
            <dt className="text-text-secondary">Evaluation strategy</dt>
            <dd className="mt-0.5 text-text-primary">
              Chronological walk-forward validation (no random shuffle)
            </dd>
          </div>
          <div className="py-2.5">
            <dt className="text-text-secondary">Planned feature inputs</dt>
            <dd className="mt-0.5 text-text-primary">
              Rolling 3-month income/spend, recurring commitment calendar, day-of-month liquidity, seasonal flags
            </dd>
          </div>
          <div className="py-2.5">
            <dt className="text-text-secondary">Stage 1 limitations</dt>
            <dd className="mt-0.5 text-text-primary">
              All forecast values and uncertainty bands shown here are synthetic placeholders for UX validation.
            </dd>
          </div>
        </dl>
      </Drawer>
    </div>
  );
}
