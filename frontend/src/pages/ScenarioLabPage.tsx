import { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Users } from 'lucide-react';
import { formatApiErrorMessage } from '@/api/errors';
import { getCluster } from '@/api/forecast.api';
import type { ClusteringResultResponse, ClusterProfileSchema } from '@/api/types';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';

const CLUSTER_TONE: Record<string, 'positive' | 'warning' | 'negative' | 'accent' | 'neutral'> = {
  'Savings-Oriented': 'positive',
  'Balanced': 'accent',
  'High-Spending': 'warning',
  'Debt-Heavy': 'negative',
  'Investment-Focused': 'positive',
  'Low-Liquidity': 'warning',
};

function featureLabel(key: string): string {
  const map: Record<string, string> = {
    savings_rate_pct: 'Savings Rate',
    expense_ratio_pct: 'Expense Ratio',
    dti_ratio_pct: 'Debt-to-Income',
    emergency_fund_months: 'Emergency Fund',
    net_worth_to_income: 'Net Worth / Annual Income',
    num_active_liabilities: 'Active Liabilities',
  };
  return map[key] ?? key.replace(/_/g, ' ');
}

function formatFeatureValue(key: string, v: number): string {
  if (key === 'num_active_liabilities') return String(Math.round(v));
  if (key === 'net_worth_to_income') return v.toFixed(2) + 'x';
  if (key === 'emergency_fund_months') return v.toFixed(1) + ' mo';
  return v.toFixed(1) + '%';
}

function ClusterCard({ profile, isAssigned }: { profile: ClusterProfileSchema; isAssigned: boolean }) {
  const tone = CLUSTER_TONE[profile.label] ?? 'neutral';
  return (
    <div
      className={`rounded-lg border p-4 text-xs transition-all ${
        isAssigned
          ? 'border-accent bg-accent/5 shadow-md ring-1 ring-accent/30'
          : 'border-border bg-surface opacity-70'
      }`}
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="font-semibold text-text-primary">{profile.label}</span>
        {isAssigned && (
          <FinancialStatusIndicator label="Your Profile" tone={tone} />
        )}
      </div>
      <p className="text-text-secondary">{profile.description}</p>
      <dl className="mt-3 space-y-1 text-[11px]">
        <div className="flex justify-between">
          <dt className="text-text-secondary">Typical savings rate</dt>
          <dd className="font-medium">{profile.typical_savings_rate}</dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-text-secondary">Income range</dt>
          <dd className="font-medium">{profile.typical_income_range}</dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-text-secondary">Expense ratio</dt>
          <dd className="font-medium">{profile.typical_expense_ratio}</dd>
        </div>
      </dl>
      {isAssigned && profile.improvement_areas.length > 0 && (
        <div className="mt-3">
          <p className="mb-1 font-semibold text-text-primary">Recommended improvements</p>
          <ul className="list-disc space-y-0.5 pl-4 text-text-secondary">
            {profile.improvement_areas.map((a, i) => <li key={i}>{a}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}

export function ScenarioLabPage() {
  const [data, setData] = useState<ClusteringResultResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await getCluster());
    } catch (err) {
      setError(formatApiErrorMessage(err, 'Unable to load financial behaviour cluster.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Financial Behaviour Profile"
        description="K-Means clustering identifies your financial behaviour pattern from your live portfolio data."
        meta={
          data ? (
            <span className="text-xs text-text-secondary">
              Model: {data.model_version}
              {data.silhouette_score !== null && ` · Silhouette: ${data.silhouette_score.toFixed(3)}`}
            </span>
          ) : undefined
        }
        actions={
          <Button variant="secondary" size="sm" onClick={() => void load()} disabled={loading}>
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh
          </Button>
        }
      />

      {loading && !data ? (
        <div className="space-y-4">
          <LoadingSkeleton className="h-36" />
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[...Array(6)].map((_, i) => <LoadingSkeleton key={i} className="h-48" />)}
          </div>
        </div>
      ) : error && !data ? (
        <ErrorState title="Clustering unavailable" description={error} onRetry={() => void load()} />
      ) : data ? (
        <>
          {/* Assigned profile banner */}
          <div className={`rounded-lg border p-5 ${
            CLUSTER_TONE[data.assigned_label] === 'positive' ? 'border-positive/30 bg-positive/5' :
            CLUSTER_TONE[data.assigned_label] === 'negative' ? 'border-negative/30 bg-negative/5' :
            'border-warning/30 bg-warning/5'
          }`}>
            <div className="flex flex-wrap items-center gap-3">
              <Users className="h-6 w-6 text-accent" aria-hidden="true" />
              <div>
                <p className="text-xs text-text-secondary">Your financial behaviour profile</p>
                <p className="text-xl font-bold text-text-primary">{data.assigned_label}</p>
              </div>
            </div>
            <p className="mt-2 text-sm text-text-secondary">{data.assigned_description}</p>
          </div>

          {/* Input features used */}
          <div className="rounded-lg border border-border bg-surface p-5 shadow-xs">
            <h2 className="mb-3 text-sm font-semibold text-text-primary">Features Used for Clustering</h2>
            <dl className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3 text-xs">
              {Object.entries(data.input_features).map(([k, v]) => (
                <div key={k} className="rounded-md border border-border bg-surface-subtle/40 p-2">
                  <dt className="text-text-secondary">{featureLabel(k)}</dt>
                  <dd className="mt-0.5 font-semibold tabular-nums text-text-primary">
                    {formatFeatureValue(k, v)}
                  </dd>
                </div>
              ))}
            </dl>
            <p className="mt-3 text-[11px] italic text-text-secondary">{data.data_note}</p>
          </div>

          {/* All cluster profiles */}
          <div>
            <h2 className="mb-3 text-sm font-semibold text-text-primary">All Financial Behaviour Profiles</h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {data.all_profiles.map((p) => (
                <ClusterCard
                  key={p.cluster_id}
                  profile={p}
                  isAssigned={p.cluster_id === data.assigned_cluster_id}
                />
              ))}
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
}
