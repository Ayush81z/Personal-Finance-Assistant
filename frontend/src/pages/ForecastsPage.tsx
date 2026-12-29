import { useCallback, useEffect, useState } from 'react';
import { AlertCircle, RefreshCw } from 'lucide-react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { documentsApi } from '@/api/documents.api';
import { formatApiErrorMessage } from '@/api/errors';
import { getForecast } from '@/api/forecast.api';
import type { ForecastResultSchema, FullForecastResponse } from '@/api/types';
import { PageHeader } from '@/components/shared/PageHeader';
import { ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';

// ── helpers ────────────────────────────────────────────────────────────────

function fmt(v: number) {
  return `₹${Math.round(v).toLocaleString('en-IN')}`;
}

function metricBadge(label: string, value: number | null, unit = '') {
  if (value === null) return null;
  return (
    <span className="rounded bg-surface-subtle px-2 py-0.5 text-[11px] tabular-nums text-text-secondary">
      {label} {typeof value === 'number' ? value.toFixed(2) : value}
      {unit}
    </span>
  );
}

// ── ForecastCard ────────────────────────────────────────────────────────────

function ForecastCard({ result, title }: { result: ForecastResultSchema; title: string }) {
  if (result.insufficient_data) {
    return (
      <div className="rounded-lg border border-border bg-surface p-5 shadow-xs">
        <h3 className="mb-2 text-sm font-semibold text-text-primary">{title}</h3>
        <div className="flex items-start gap-2 rounded-md border border-warning/30 bg-warning/5 p-3 text-xs text-warning">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{result.data_note}</span>
        </div>
      </div>
    );
  }

  const chartData = result.points.map((p) => ({
    month: p.month_key,
    predicted: p.predicted,
    lower: p.lower_bound,
    upper: p.upper_bound,
    band: [p.lower_bound, p.upper_bound] as [number, number],
  }));

  return (
    <div className="rounded-lg border border-border bg-surface p-5 shadow-xs">
      <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
        <h3 className="text-sm font-semibold text-text-primary">{title}</h3>
        <div className="flex flex-wrap gap-1.5">
          {metricBadge('MAE', result.mae, '₹')}
          {metricBadge('RMSE', result.rmse, '₹')}
          {result.r2 !== null && metricBadge('R²', result.r2)}
          <span className="rounded bg-accent/10 px-2 py-0.5 text-[11px] text-accent">
            {result.model_used}
          </span>
        </div>
      </div>

      <div className="h-52 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={chartData} margin={{ top: 4, right: 8, bottom: 0, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E4E7EC" />
            <XAxis dataKey="month" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} tickFormatter={(v: number) => `₹${Math.round(v / 1000)}k`} />
            <Tooltip formatter={(v: number) => fmt(v)} />
            <Area
              dataKey="band"
              name="Uncertainty band"
              fill="#176B5B"
              fillOpacity={0.12}
              stroke="none"
            />
            <Line
              type="monotone"
              dataKey="predicted"
              name="Predicted"
              stroke="#176B5B"
              strokeWidth={2}
              dot={{ r: 4 }}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-3 overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-border text-left text-text-secondary">
              <th className="pb-1.5 pr-4 font-medium">Month</th>
              <th className="pb-1.5 pr-4 text-right font-medium">Predicted</th>
              <th className="pb-1.5 pr-4 text-right font-medium">Lower</th>
              <th className="pb-1.5 text-right font-medium">Upper</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {result.points.map((p) => (
              <tr key={p.month_key}>
                <td className="py-1.5 pr-4 tabular-nums">{p.month_key}</td>
                <td className="py-1.5 pr-4 text-right font-medium tabular-nums">{fmt(p.predicted)}</td>
                <td className="py-1.5 pr-4 text-right tabular-nums text-text-secondary">{fmt(p.lower_bound)}</td>
                <td className="py-1.5 text-right tabular-nums text-text-secondary">{fmt(p.upper_bound)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="mt-3 text-[11px] italic text-text-secondary">{result.data_note}</p>
    </div>
  );
}

// ── Page ────────────────────────────────────────────────────────────────────

export function ForecastsPage() {
  const [data, setData] = useState<FullForecastResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshingSpark, setRefreshingSpark] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [horizon, setHorizon] = useState(3);

  const load = useCallback(
    async (h: number) => {
      setLoading(true);
      setError(null);
      try {
        setData(await getForecast(h));
      } catch (err) {
        setError(formatApiErrorMessage(err, 'Unable to load forecasts.'));
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  const handleRefreshSpark = useCallback(async () => {
    setRefreshingSpark(true);
    setError(null);
    try {
      await documentsApi.refreshMonthlyAnalytics();
      await load(horizon);
    } catch (err) {
      setError(formatApiErrorMessage(err, 'Unable to run PySpark analytics ETL.'));
    } finally {
      setRefreshingSpark(false);
    }
  }, [horizon, load]);

  useEffect(() => {
    void load(horizon);
  }, [load, horizon]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Financial Forecasts"
        description="ML-driven predictions for expenses, income, savings and cash flow using your actual transaction history."
        meta={
          data ? (
            <span className="text-xs text-text-secondary">
              Based on {data.history_months} month(s) of history · Generated{' '}
              {new Date(data.generated_at).toLocaleString('en-IN')}
            </span>
          ) : undefined
        }
        actions={
          <div className="flex items-center gap-2">
            <select
              value={horizon}
              onChange={(e) => setHorizon(Number(e.target.value))}
              className="rounded-md border border-border bg-surface px-3 py-1.5 text-xs text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
              aria-label="Forecast horizon"
            >
              {[1, 2, 3, 6, 12].map((h) => (
                <option key={h} value={h}>{h} month{h > 1 ? 's' : ''}</option>
              ))}
            </select>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void handleRefreshSpark()}
              disabled={refreshingSpark || loading}
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${refreshingSpark ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              {refreshingSpark ? 'Running PySpark…' : 'Run PySpark Analytics'}
            </Button>
            <Button variant="secondary" size="sm" onClick={() => void load(horizon)} disabled={loading}>
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
              Refresh
            </Button>
          </div>
        }
      />

      {loading && !data ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <LoadingSkeleton className="h-72" />
          <LoadingSkeleton className="h-72" />
          <LoadingSkeleton className="h-72" />
          <LoadingSkeleton className="h-72" />
        </div>
      ) : error && !data ? (
        <ErrorState title="Unable to load forecasts" description={error} onRetry={() => void load(horizon)} />
      ) : data ? (
        <>
          <div className="grid gap-4 lg:grid-cols-2">
            <ForecastCard result={data.expenses} title="Monthly Expenses Forecast" />
            <ForecastCard result={data.income} title="Monthly Income Forecast" />
            <ForecastCard result={data.savings} title="Monthly Savings Forecast" />
            <ForecastCard result={data.cash_flow} title="Cash Flow Forecast" />
          </div>
          {data.net_worth && (
            <ForecastCard result={data.net_worth} title="Net Worth Projection" />
          )}
          <p className="text-[11px] text-text-secondary">
            Forecasts use Linear Regression, Random Forest, and Gradient Boosting evaluated by MAE on
            a time-based hold-out split. Uncertainty band = ±1.5σ of training residuals. Predictions
            are clearly distinguished from actual values and require sufficient historical data.
          </p>
        </>
      ) : null}
    </div>
  );
}
