import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Brain, RefreshCw, ShieldCheck, ShieldOff, TrendingUp } from 'lucide-react';
import { formatApiErrorMessage } from '@/api/errors';
import { getMlInsights } from '@/api/ml.api';
import type { FullMlInsightsResponse, RiskFeatureContribution } from '@/api/types';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

type RiskTone = 'positive' | 'warning' | 'negative';

function riskTone(label: string): RiskTone {
  if (label === 'Low') return 'positive';
  if (label === 'Moderate') return 'warning';
  return 'negative';
}

function RiskIcon({ label }: { label: string }) {
  if (label === 'Low') return <ShieldCheck className="h-5 w-5 text-positive" aria-hidden="true" />;
  if (label === 'Moderate')
    return <AlertTriangle className="h-5 w-5 text-warning" aria-hidden="true" />;
  return <ShieldOff className="h-5 w-5 text-negative" aria-hidden="true" />;
}

function confidenceBar(value: number, colour: string) {
  return (
    <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-surface-subtle">
      <div
        className={`h-full rounded-full ${colour}`}
        style={{ width: `${Math.round(value * 100)}%` }}
      />
    </div>
  );
}

function featureLabel(key: string): string {
  const map: Record<string, string> = {
    income_monthly: 'Monthly Income',
    expenses_monthly: 'Monthly Expenses',
    savings_rate_pct: 'Savings Rate',
    dti_ratio_pct: 'Debt-to-Income Ratio',
    emergency_fund_months: 'Emergency Fund',
    total_liabilities: 'Total Liabilities',
    net_worth: 'Net Worth',
    num_active_liabilities: 'Active Liabilities',
  };
  return map[key] ?? key.replace(/_/g, ' ');
}

function formatFeatureValue(key: string, value: number): string {
  if (key.includes('pct') || key.includes('rate')) return `${value.toFixed(1)}%`;
  if (key === 'emergency_fund_months') return `${value.toFixed(1)} mo`;
  if (key === 'num_active_liabilities') return String(Math.round(value));
  return `₹${value.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
}

// ---------------------------------------------------------------------------
// Sub-components
// ---------------------------------------------------------------------------

function RiskCard({ data }: { data: FullMlInsightsResponse }) {
  const { risk } = data;
  const tone = riskTone(risk.risk_label);
  const ringColour =
    tone === 'positive'
      ? 'border-positive/30 bg-positive/5'
      : tone === 'warning'
        ? 'border-warning/30 bg-warning/5'
        : 'border-negative/30 bg-negative/5';

  return (
    <div className={`rounded-lg border p-5 ${ringColour}`}>
      <div className="flex items-center gap-3">
        <RiskIcon label={risk.risk_label} />
        <div>
          <p className="text-xs font-medium text-text-secondary">Financial Risk Classification</p>
          <p className="text-xl font-bold text-text-primary">{risk.risk_label} Risk</p>
        </div>
        <div className="ml-auto text-right">
          <p className="text-xs text-text-secondary">Confidence</p>
          <p className="text-lg font-semibold tabular-nums text-text-primary">
            {(risk.confidence * 100).toFixed(1)}%
          </p>
        </div>
      </div>

      {/* Probability bars */}
      <div className="mt-4 grid grid-cols-3 gap-3">
        {Object.entries(risk.probabilities).map(([label, prob]) => {
          const t = riskTone(label);
          const barColour =
            t === 'positive' ? 'bg-positive' : t === 'warning' ? 'bg-warning' : 'bg-negative';
          return (
            <div key={label} className="text-xs">
              <div className="flex justify-between">
                <span className="text-text-secondary">{label}</span>
                <span className="tabular-nums font-medium text-text-primary">
                  {(prob * 100).toFixed(1)}%
                </span>
              </div>
              {confidenceBar(prob, barColour)}
            </div>
          );
        })}
      </div>

      <p className="mt-3 text-[11px] text-text-secondary italic">{risk.data_note}</p>
    </div>
  );
}

function FeatureContributionsCard({
  contributions,
}: {
  contributions: RiskFeatureContribution[];
}) {
  const maxImportance = Math.max(...contributions.map((c) => c.importance), 0.01);

  return (
    <div className="rounded-lg border border-border bg-surface p-5 shadow-xs">
      <div className="mb-3 flex items-center gap-2">
        <TrendingUp className="h-4 w-4 text-accent" aria-hidden="true" />
        <h3 className="text-sm font-semibold text-text-primary">Risk Factor Breakdown</h3>
      </div>
      <p className="mb-4 text-xs text-text-secondary">
        Feature importance from the Random Forest classifier, ordered by contribution to the risk
        prediction.
      </p>
      <ul className="space-y-3">
        {contributions.map((c) => (
          <li key={c.feature} className="text-xs">
            <div className="flex items-center justify-between">
              <span className="font-medium text-text-primary">{featureLabel(c.feature)}</span>
              <span className="tabular-nums text-text-secondary">
                {formatFeatureValue(c.feature, c.value)}
              </span>
            </div>
            <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-surface-subtle">
              <div
                className="h-full rounded-full bg-accent"
                style={{ width: `${(c.importance / maxImportance) * 100}%` }}
              />
            </div>
            <p className="mt-0.5 text-[11px] text-text-secondary">{c.explanation}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}

function TransactionPredictionsCard({ data }: { data: FullMlInsightsResponse }) {
  const predictions = data.recent_transaction_predictions;

  if (predictions.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-surface p-5 shadow-xs">
        <div className="mb-3 flex items-center gap-2">
          <Brain className="h-4 w-4 text-accent" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-text-primary">Transaction Category Predictions</h3>
        </div>
        <EmptyState
          title="No recent transactions"
          description="Record or import transactions to see ML-predicted categories."
        />
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-border bg-surface p-5 shadow-xs">
      <div className="mb-1 flex items-center gap-2">
        <Brain className="h-4 w-4 text-accent" aria-hidden="true" />
        <h3 className="text-sm font-semibold text-text-primary">Transaction Category Predictions</h3>
      </div>
      <p className="mb-4 text-xs text-text-secondary">
        ML-predicted spending categories for your {predictions.length} most recent transactions.
        Confidence reflects model certainty, not financial accuracy.
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-border text-left text-text-secondary">
              <th className="pb-2 pr-3 font-medium">Description</th>
              <th className="pb-2 pr-3 text-right font-medium">Amount</th>
              <th className="pb-2 pr-3 font-medium">Predicted Category</th>
              <th className="pb-2 text-right font-medium">Confidence</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {predictions.map((p, i) => (
              <tr key={i} className="text-text-primary">
                <td className="max-w-[180px] truncate py-2 pr-3 text-text-secondary">
                  {p.description}
                </td>
                <td className="py-2 pr-3 text-right tabular-nums">
                  ₹{Number(p.amount).toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                </td>
                <td className="py-2 pr-3">
                  <span className="rounded-full bg-accent/10 px-2 py-0.5 text-[11px] font-medium text-accent">
                    {p.category}
                  </span>
                </td>
                <td className="py-2 text-right tabular-nums">
                  <span
                    className={
                      p.confidence >= 0.75
                        ? 'text-positive'
                        : p.confidence >= 0.5
                          ? 'text-warning'
                          : 'text-negative'
                    }
                  >
                    {(p.confidence * 100).toFixed(0)}%
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-[11px] italic text-text-secondary">
        {predictions[0]?.data_note}
      </p>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main exported panel
// ---------------------------------------------------------------------------

export function MlInsightsPanel() {
  const [data, setData] = useState<FullMlInsightsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await getMlInsights();
      setData(result);
    } catch (err) {
      setError(formatApiErrorMessage(err, 'Unable to load ML insights.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <LoadingSkeleton className="h-36" />
        <div className="grid gap-4 lg:grid-cols-2">
          <LoadingSkeleton className="h-64" />
          <LoadingSkeleton className="h-64" />
        </div>
      </div>
    );
  }

  if (error && !data) {
    return <ErrorState title="ML insights unavailable" description={error} onRetry={() => void load()} />;
  }

  if (!data) return null;

  return (
    <div className="space-y-4">
      {/* Header row */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold text-text-primary">
            ML Classification Insights
          </h2>
          <p className="text-xs text-text-secondary">
            Risk classification and transaction categorisation derived from your actual financial
            data. Models trained on clearly-labelled synthetic data; predictions use your live
            portfolio.
          </p>
        </div>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => void load()}
          disabled={loading}
          aria-label="Refresh ML insights"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
          Refresh
        </Button>
      </div>

      {/* Risk classification card — full width */}
      <RiskCard data={data} />

      {/* Feature breakdown + transaction predictions side-by-side on large screens */}
      <div className="grid gap-4 lg:grid-cols-2">
        <FeatureContributionsCard contributions={data.risk.feature_contributions} />
        <TransactionPredictionsCard data={data} />
      </div>

      {/* Model metadata footer */}
      <div className="rounded-md border border-border bg-surface-subtle/40 px-4 py-3 text-[11px] text-text-secondary">
        <span className="font-medium">Model versions: </span>
        Risk — <code>{data.risk.model_version}</code> · Transactions —{' '}
        <code>{data.recent_transaction_predictions[0]?.model_version ?? 'gb-v1-synthetic'}</code>
        {' · '}
        <span>Last computed: {new Date(data.generated_at).toLocaleString('en-IN')}</span>
      </div>
    </div>
  );
}
