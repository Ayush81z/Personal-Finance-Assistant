import { useMemo, useState } from 'react';
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ChartContainer } from '@/components/shared/ChartContainer';
import { formatCurrency } from '@/lib/currency';
import type { CurrencyCode, FinancialSnapshot, OverviewPeriod } from '@/types/financial';

interface IncomeExpenseChartProps {
  snapshots: FinancialSnapshot[];
  period: OverviewPeriod;
  currency?: CurrencyCode;
}

interface ChartDatum {
  label: string;
  income: number;
  expenditure: number;
  netCashFlow: number;
}

export function IncomeExpenseChart({
  snapshots,
  period,
  currency = 'INR',
}: IncomeExpenseChartProps) {
  const [showNetSeries, setShowNetSeries] = useState(true);

  const data: ChartDatum[] = useMemo(() => {
    if (period === 'quarterly') {
      const quarters: Array<'Q1' | 'Q2' | 'Q3'> = ['Q1', 'Q2', 'Q3'];
      return quarters.map((q) => {
        const items = snapshots.filter((s) => s.quarterLabel === q);
        const income = items.reduce((sum, i) => sum + i.incomeMinor, 0);
        const expenditure = items.reduce((sum, i) => sum + i.expenditureMinor, 0);
        return {
          label: `${q} FY26-27`,
          income: income / 100,
          expenditure: expenditure / 100,
          netCashFlow: (income - expenditure) / 100,
        };
      });
    }

    return snapshots.map((s) => ({
      label: s.periodLabel.replace(' 2026', ''),
      income: s.incomeMinor / 100,
      expenditure: s.expenditureMinor / 100,
      netCashFlow: s.netCashFlowMinor / 100,
    }));
  }, [snapshots, period]);

  const subtitle =
    period === 'quarterly'
      ? 'Quarterly observed totals (Apr–Dec 2026, excluding internal transfers)'
      : 'Monthly observed cash inflows vs outflows (Apr–Dec 2026, excluding internal transfers)';

  return (
    <ChartContainer
      title="Income vs Expenditure"
      subtitle={subtitle}
      actions={
        <label className="inline-flex cursor-pointer items-center gap-2 rounded-md border border-border bg-bg px-2.5 py-1.5 text-xs font-medium text-text-primary">
          <input
            type="checkbox"
            checked={showNetSeries}
            onChange={(e) => setShowNetSeries(e.target.checked)}
            className="h-3.5 w-3.5 accent-accent"
          />
          <span>Net cash flow series</span>
        </label>
      }
      footer={
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-4">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-xs bg-accent" aria-hidden="true" />
              Income
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-xs bg-[#98A2B3]" aria-hidden="true" />
              Expenditure
            </span>
            {showNetSeries && (
              <span className="inline-flex items-center gap-1.5">
                <span className="h-0.5 w-3.5 bg-[#182230]" aria-hidden="true" />
                Net cash flow
              </span>
            )}
          </div>
          <span>Observed synthetic ledger · Internal transfers excluded</span>
        </div>
      }
    >
      <div className="h-[280px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 8, right: 8, left: 4, bottom: 0 }}>
            <CartesianGrid stroke="#E4E7EC" strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey="label"
              tick={{ fill: '#667085', fontSize: 12 }}
              axisLine={{ stroke: '#E4E7EC' }}
              tickLine={false}
            />
            <YAxis
              tick={{ fill: '#667085', fontSize: 12 }}
              axisLine={false}
              tickLine={false}
              width={64}
              tickFormatter={(val: number) =>
                formatCurrency(Math.round(val * 100), currency, { compact: true })
              }
            />
            <RechartsTooltip
              cursor={{ fill: '#F2F4F7', opacity: 0.6 }}
              contentStyle={{
                backgroundColor: '#FFFFFF',
                borderColor: '#E4E7EC',
                borderRadius: '8px',
                fontSize: '12px',
                boxShadow: '0 4px 8px -2px rgb(16 24 40 / 0.08)',
              }}
              formatter={(value: number, name: string) => [
                formatCurrency(Math.round(value * 100), currency),
                name,
              ]}
            />
            <Bar
              dataKey="income"
              name="Income"
              fill="#176B5B"
              radius={[4, 4, 0, 0]}
              maxBarSize={28}
            />
            <Bar
              dataKey="expenditure"
              name="Expenditure"
              fill="#98A2B3"
              radius={[4, 4, 0, 0]}
              maxBarSize={28}
            />
            {showNetSeries && (
              <Line
                type="monotone"
                dataKey="netCashFlow"
                name="Net Cash Flow"
                stroke="#182230"
                strokeWidth={2}
                dot={{ r: 3, fill: '#182230' }}
                activeDot={{ r: 4.5 }}
              />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </ChartContainer>
  );
}
