import { useEffect, useState } from 'react';
import { Archive, Edit2, Plus, RefreshCw } from 'lucide-react';
import { documentsApi } from '@/api/documents.api';
import { formatApiErrorMessage } from '@/api/errors';
import type { ImportRecordResponse, MonthlyAnalyticsResponse } from '@/api/types';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { Dialog, Drawer } from '@/components/shared/Dialog';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { formatCurrency, formatShortDate } from '@/lib/currency';
import type { DataSource, ImportJob } from '@/types/financial';

export function DataSourcesPage() {
  const {
    accounts,
    dataSources,
    importJobs,
    sourcesLoading,
    sourcesError,
    loadSourcesData,
    loadImportRecords,
    createDataSource,
    updateDataSource,
    archiveDataSource,
  } = useFinancialStore();
  const { pushToast } = useToast();

  useEffect(() => {
    void loadSourcesData();
  }, [loadSourcesData]);

  const [sourceDialogOpen, setSourceDialogOpen] = useState(false);
  const [editingSource, setEditingSource] = useState<DataSource | null>(null);
  const [sourceName, setSourceName] = useState('');
  const [sourceType, setSourceType] = useState('bank_account');
  const [linkedAccountId, setLinkedAccountId] = useState('');
  const [saving, setSaving] = useState(false);

  const [selectedImport, setSelectedImport] = useState<ImportJob | null>(null);
  const [importRecords, setImportRecords] = useState<ImportRecordResponse[]>([]);
  const [recordsLoading, setRecordsLoading] = useState(false);

  const [analytics, setAnalytics] = useState<MonthlyAnalyticsResponse[]>([]);
  const [refreshingAnalytics, setRefreshingAnalytics] = useState(false);

  useEffect(() => {
    void documentsApi
      .listMonthlyAnalytics()
      .then(setAnalytics)
      .catch(() => setAnalytics([]));
  }, []);

  const handleRefreshAnalytics = async () => {
    setRefreshingAnalytics(true);
    try {
      const rows = await documentsApi.refreshMonthlyAnalytics();
      setAnalytics(rows);
      pushToast({
        title: 'PySpark analytics refreshed',
        description: `${rows.length} monthly record(s) computed in PostgreSQL.`,
        tone: 'positive',
      });
    } catch (err) {
      pushToast({
        title: 'Analytics refresh failed',
        description: formatApiErrorMessage(err, 'Unable to run PySpark analytics ETL.'),
        tone: 'negative',
      });
    } finally {
      setRefreshingAnalytics(false);
    }
  };

  const openCreate = () => {
    setEditingSource(null);
    setSourceName('');
    setSourceType('bank_account');
    setLinkedAccountId('');
    setSourceDialogOpen(true);
  };

  const openEdit = (src: DataSource) => {
    setEditingSource(src);
    setSourceName(src.name);
    setSourceType(src.sourceType);
    setLinkedAccountId('');
    setSourceDialogOpen(true);
  };

  const handleSaveSource = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sourceName.trim()) return;
    setSaving(true);
    try {
      if (editingSource) {
        await updateDataSource(editingSource.id, {
          sourceName: sourceName.trim(),
          sourceType,
          linkedAccountId: linkedAccountId || null,
        });
        pushToast({ title: 'Data source updated', description: sourceName.trim(), tone: 'positive' });
      } else {
        await createDataSource({
          sourceName: sourceName.trim(),
          sourceType,
          linkedAccountId: linkedAccountId || null,
        });
        pushToast({ title: 'Data source created', description: sourceName.trim(), tone: 'positive' });
      }
      setSourceDialogOpen(false);
    } catch (err) {
      pushToast({
        title: 'Save failed',
        description: formatApiErrorMessage(err),
        tone: 'negative',
      });
    } finally {
      setSaving(false);
    }
  };

  const openImportInspector = async (job: ImportJob) => {
    setSelectedImport(job);
    setImportRecords([]);
    setRecordsLoading(true);
    try {
      const res = await loadImportRecords(job.id);
      setImportRecords(res.items);
    } catch {
      setImportRecords([]);
    } finally {
      setRecordsLoading(false);
    }
  };

  const importColumns: DataTableColumn<ImportJob>[] = [
    {
      key: 'id',
      header: 'Batch',
      render: (row) => <span className="font-mono text-xs">{row.id.slice(0, 8)}…</span>,
    },
    {
      key: 'date',
      header: 'Started',
      render: (row) => (
        <span className="text-xs text-text-secondary">{formatShortDate(row.startedAt)}</span>
      ),
    },
    {
      key: 'counts',
      header: 'Imported / Dup / Skipped',
      render: (row) => (
        <span className="text-xs tabular-nums">
          {row.acceptedRecords ?? 0} / {row.duplicatesSkipped} / {row.rejectedCount ?? 0}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => <FinancialStatusIndicator label={row.status} tone="neutral" />,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Data Sources & Analytics"
        description="Configured financial sources, import history, and PySpark monthly analytics."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="md"
              disabled={refreshingAnalytics}
              onClick={() => void handleRefreshAnalytics()}
            >
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
              {refreshingAnalytics ? 'Computing…' : 'Refresh PySpark Analytics'}
            </Button>
            <Button variant="primary" size="md" onClick={openCreate}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add data source
            </Button>
          </div>
        }
      />

      {sourcesLoading && dataSources.length === 0 && importJobs.length === 0 ? (
        <div className="space-y-3">
          <LoadingSkeleton className="h-28 w-full" />
          <LoadingSkeleton className="h-28 w-full" />
        </div>
      ) : sourcesError && dataSources.length === 0 ? (
        <ErrorState
          title="Unable to load data sources"
          description={sourcesError}
          onRetry={() => void loadSourcesData()}
        />
      ) : (
        <>
          <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
            <h2 className="mb-3 text-base font-semibold text-text-primary">Configured Sources</h2>
            {dataSources.length === 0 ? (
              <EmptyState
                title="No data sources configured"
                description="Add a source configuration to track where uploaded statements originate."
              />
            ) : (
              <ul className="divide-y divide-border">
                {dataSources.map((src) => (
                  <li key={src.id} className="flex items-center justify-between py-3">
                    <div>
                      <p className="text-sm font-medium text-text-primary">{src.name}</p>
                      <p className="text-xs text-text-secondary">
                        {src.sourceType.replace(/_/g, ' ')} ·{' '}
                        {src.associatedAccount ?? 'Unlinked account'}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <FinancialStatusIndicator label={src.processingStatus} tone="positive" />
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => openEdit(src)}
                        aria-label={`Edit ${src.name}`}
                      >
                        <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => {
                          void archiveDataSource(src.id).then(() =>
                            pushToast({
                              title: 'Source archived',
                              description: src.name,
                              tone: 'info',
                            }),
                          );
                        }}
                        aria-label={`Archive ${src.name}`}
                      >
                        <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
            <h2 className="mb-3 text-base font-semibold text-text-primary">
              PySpark Monthly Analytics
            </h2>
            {analytics.length === 0 ? (
              <EmptyState
                title="No monthly analytics computed yet"
                description="Click Refresh PySpark Analytics or run the Spark ETL CLI to compute monthly summaries."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead className="border-b border-border text-text-secondary">
                    <tr>
                      <th className="py-2 pr-3">Month</th>
                      <th className="py-2 pr-3">Income</th>
                      <th className="py-2 pr-3">Expenditure</th>
                      <th className="py-2 pr-3">Net Savings</th>
                      <th className="py-2 pr-3">Savings Rate</th>
                      <th className="py-2">Top Category</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {analytics.map((row) => (
                      <tr key={row.id}>
                        <td className="py-2 pr-3 font-mono font-medium">{row.month_key}</td>
                        <td className="py-2 pr-3 tabular-nums">
                          {formatCurrency(Math.round(Number(row.total_income) * 100), 'INR')}
                        </td>
                        <td className="py-2 pr-3 tabular-nums">
                          {formatCurrency(Math.round(Number(row.total_expenditure) * 100), 'INR')}
                        </td>
                        <td className="py-2 pr-3 tabular-nums">
                          {formatCurrency(Math.round(Number(row.net_savings) * 100), 'INR')}
                        </td>
                        <td className="py-2 pr-3 tabular-nums">{row.savings_rate}%</td>
                        <td className="py-2 text-text-secondary">{row.top_category ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
            <h2 className="mb-3 text-base font-semibold text-text-primary">Import History</h2>
            {importJobs.length === 0 ? (
              <EmptyState
                title="No import batches recorded"
                description="Uploaded and confirmed statement imports will appear here."
              />
            ) : (
              <DataTable
                caption="Import history"
                columns={importColumns}
                rows={importJobs}
                getRowKey={(r) => r.id}
                onRowClick={(r) => void openImportInspector(r)}
              />
            )}
          </section>
        </>
      )}

      <Dialog
        open={sourceDialogOpen}
        onOpenChange={setSourceDialogOpen}
        title={editingSource ? 'Edit Data Source' : 'Add Data Source'}
        description="Source configurations do not establish live bank API connections."
      >
        <form onSubmit={handleSaveSource} className="space-y-4">
          <div>
            <label htmlFor="src-name" className="block text-xs font-medium text-text-primary">
              Source name
            </label>
            <input
              id="src-name"
              type="text"
              required
              value={sourceName}
              onChange={(e) => setSourceName(e.target.value)}
              placeholder="e.g. HDFC Savings Statement"
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="src-type" className="block text-xs font-medium text-text-primary">
              Source type
            </label>
            <select
              id="src-type"
              value={sourceType}
              onChange={(e) => setSourceType(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
            >
              <option value="bank_account">Bank statement</option>
              <option value="credit_card">Credit card statement</option>
              <option value="employment_income">Payslip / Employment</option>
              <option value="investment_account">Investment statement</option>
              <option value="manual_declaration">Manual declaration</option>
            </select>
          </div>
          <div>
            <label htmlFor="src-acc" className="block text-xs font-medium text-text-primary">
              Linked account (optional)
            </label>
            <select
              id="src-acc"
              value={linkedAccountId}
              onChange={(e) => setLinkedAccountId(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
            >
              <option value="">None</option>
              {accounts.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setSourceDialogOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? 'Saving...' : 'Save source'}
            </Button>
          </div>
        </form>
      </Dialog>

      <Drawer
        open={Boolean(selectedImport)}
        onOpenChange={(o) => !o && setSelectedImport(null)}
        title={`Import Batch ${selectedImport?.id.slice(0, 8) ?? ''}`}
        description="Persisted import batch summary."
      >
        {recordsLoading ? (
          <LoadingSkeleton className="h-24 w-full" />
        ) : importRecords.length === 0 ? (
          <p className="text-xs text-text-secondary">
            Direct document imports are linked directly to your ledger transactions.
          </p>
        ) : (
          <ul className="divide-y divide-border text-xs">
            {importRecords.map((rec) => (
              <li key={rec.id} className="py-2.5">
                <div className="flex items-center justify-between">
                  <span className="font-medium">Row #{rec.source_row_number}</span>
                  <FinancialStatusIndicator label={rec.validation_status} tone="neutral" />
                </div>
              </li>
            ))}
          </ul>
        )}
      </Drawer>
    </div>
  );
}
