import { useEffect, useState } from 'react';
import { Archive, ChevronDown, ChevronUp, Edit2, ExternalLink, Plus } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { formatApiErrorMessage } from '@/api/errors';
import { importsApi } from '@/api/imports.api';
import type { ImportRecordResponse, PipelineStatusResponse } from '@/api/types';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { Dialog, Drawer } from '@/components/shared/Dialog';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { ProcessingLifecycleTimeline } from '@/features/ingestion/ProcessingLifecycleTimeline';
import { formatShortDate } from '@/lib/currency';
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

  const navigate = useNavigate();
  const [sourceDialogOpen, setSourceDialogOpen] = useState(false);
  const [editingSource, setEditingSource] = useState<DataSource | null>(null);
  const [sourceName, setSourceName] = useState('');
  const [sourceType, setSourceType] = useState('bank_account');
  const [linkedAccountId, setLinkedAccountId] = useState('');
  const [saving, setSaving] = useState(false);

  const [selectedImport, setSelectedImport] = useState<ImportJob | null>(null);
  const [importRecords, setImportRecords] = useState<ImportRecordResponse[]>([]);
  const [recordsLoading, setRecordsLoading] = useState(false);
  const [pipelineStatus, setPipelineStatus] = useState<PipelineStatusResponse | null>(null);
  const [techExpanded, setTechExpanded] = useState(false);
  const [artifactPreview, setArtifactPreview] = useState<{
    name: string;
    data: Record<string, unknown>;
  } | null>(null);
  const [artifactLoading, setArtifactLoading] = useState(false);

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

  const importColumns: DataTableColumn<ImportJob>[] = [
    {
      key: 'id',
      header: 'Import ID',
      render: (row) => <span className="font-mono text-xs">{row.id.slice(0, 8)}</span>,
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
      header: 'Accepted / Dup / Rejected / Review',
      render: (row) => (
        <span className="text-xs tabular-nums">
          {row.acceptedRecords ?? 0} / {row.duplicatesSkipped} / {row.rejectedCount ?? 0} /{' '}
          {row.reviewRequiredCount ?? 0}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => <FinancialStatusIndicator label={row.status} tone="neutral" />,
    },
    {
      key: 'review',
      header: 'Review',
      render: (row) => (
        <Button
          type="button"
          size="sm"
          variant="secondary"
          onClick={(e) => {
            e.stopPropagation();
            navigate(`/imports/${row.id}/review`);
          }}
        >
          Open Review
        </Button>
      ),
    },
  ];

  const handleInspectImport = async (job: ImportJob) => {
    setSelectedImport(job);
    setImportRecords([]);
    setPipelineStatus(null);
    setTechExpanded(false);
    setArtifactPreview(null);
    setRecordsLoading(true);
    try {
      const [recs, pipe] = await Promise.all([
        loadImportRecords(job.id),
        importsApi.getPipelineStatus(job.id).catch(() => null),
      ]);
      setImportRecords(recs.items);
      setPipelineStatus(pipe);
    } finally {
      setRecordsLoading(false);
    }
  };

  const handleLoadArtifact = async (
    name: 'bronze' | 'silver' | 'quarantine' | 'reconciliation',
  ) => {
    if (!selectedImport) return;
    setArtifactLoading(true);
    try {
      const res = await importsApi.getArtifactPreview(selectedImport.id, name);
      setArtifactPreview({ name: res.artifact, data: res.data });
    } catch (err) {
      pushToast({
        title: 'Artifact unavailable',
        description: formatApiErrorMessage(err, 'Unable to load inspection artifact.'),
        tone: 'warning',
      });
    } finally {
      setArtifactLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Data Sources & Pipeline Runs"
        description="Configured financial sources, Airflow/PySpark pipeline execution status, and import batch history."
        actions={
          <Button variant="primary" size="md" onClick={openCreate}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            Add data source
          </Button>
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
                description="Add a source configuration to track where manual or future imported statements originate."
              />
            ) : (
              <ul className="divide-y divide-border text-xs">
                {dataSources.map((src) => (
                  <li key={src.id} className="flex items-center justify-between py-3">
                    <div>
                      <p className="font-medium text-text-primary">{src.name}</p>
                      <p className="text-text-secondary">
                        {src.sourceType.replace(/_/g, ' ')} · Updated{' '}
                        {formatShortDate(src.lastImportAt)}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <FinancialStatusIndicator label={src.processingStatus} tone="neutral" />
                      <button
                        type="button"
                        aria-label={`Edit ${src.name}`}
                        onClick={() => openEdit(src)}
                        className="rounded p-1 text-text-secondary hover:bg-surface-subtle"
                      >
                        <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        aria-label={`Archive ${src.name}`}
                        onClick={() => void archiveDataSource(src.id)}
                        className="rounded p-1 text-text-secondary hover:bg-surface-subtle hover:text-negative"
                      >
                        <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
            <h2 className="mb-3 text-base font-semibold text-text-primary">Import History</h2>
            {importJobs.length === 0 ? (
              <EmptyState
                title="No import batches recorded"
                description="Persisted import batches and row-level validation records will appear here once Stage 3 ingestion pipelines execute."
              />
            ) : (
              <DataTable
                caption="Import history"
                columns={importColumns}
                rows={importJobs}
                getRowKey={(r) => r.id}
                onRowClick={(r) => void handleInspectImport(r)}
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
        title={`Pipeline Run · ${selectedImport?.id.slice(0, 8) ?? ''}`}
        description="Processing lifecycle, Airflow task outcomes, Spark artifacts, and staged records."
      >
        {selectedImport && (
          <div className="space-y-4">
            <ProcessingLifecycleTimeline
              importBatchId={selectedImport.id}
              initialStatus={selectedImport.status}
              onOpenReview={(id) => {
                setSelectedImport(null);
                navigate(`/imports/${id}/review`);
              }}
            />

            <div className="rounded-lg border border-border bg-bg">
              <button
                type="button"
                onClick={() => setTechExpanded((v) => !v)}
                className="flex w-full items-center justify-between px-3 py-2.5 text-left text-xs font-semibold text-text-primary"
              >
                <span>Technical Execution & Pipeline Artifacts</span>
                {techExpanded ? (
                  <ChevronUp className="h-4 w-4 text-text-secondary" />
                ) : (
                  <ChevronDown className="h-4 w-4 text-text-secondary" />
                )}
              </button>
              {techExpanded && (
                <div className="space-y-3 border-t border-border p-3 text-xs">
                  {pipelineStatus ? (
                    <>
                      <div className="space-y-1 text-[11px] text-text-secondary">
                        <p>
                          DAG Run:{' '}
                          <span className="font-mono text-text-primary">
                            {pipelineStatus.airflow_dag_run_id ?? 'Not dispatched'}
                          </span>
                        </p>
                        {pipelineStatus.latest_etl_run && (
                          <p>
                            PySpark ETL: {pipelineStatus.latest_etl_run.processing_status} ·{' '}
                            {pipelineStatus.latest_etl_run.duration_ms} ms · Reconciliation:{' '}
                            {pipelineStatus.latest_etl_run.reconciliation_status}
                          </p>
                        )}
                      </div>

                      {pipelineStatus.airflow.tasks.length > 0 && (
                        <div className="space-y-1">
                          <p className="font-medium text-text-primary">Airflow Tasks</p>
                          <ul className="space-y-1">
                            {pipelineStatus.airflow.tasks.map((t) => (
                              <li
                                key={t.task_id}
                                className="flex items-center justify-between rounded bg-surface px-2 py-1 text-[11px]"
                              >
                                <span className="font-mono">{t.task_id}</span>
                                <FinancialStatusIndicator
                                  label={t.state ?? 'pending'}
                                  tone={
                                    t.state === 'success'
                                      ? 'positive'
                                      : t.state === 'failed'
                                        ? 'negative'
                                        : 'neutral'
                                  }
                                />
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      <div className="flex flex-wrap gap-2">
                        <a
                          href={pipelineStatus.dashboards.airflow_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded border border-border bg-surface px-2 py-1 text-[11px] font-medium text-accent hover:underline"
                        >
                          Airflow UI <ExternalLink className="h-3 w-3" />
                        </a>
                        <a
                          href={pipelineStatus.dashboards.spark_history_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded border border-border bg-surface px-2 py-1 text-[11px] font-medium text-accent hover:underline"
                        >
                          Spark History Server <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>

                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {(['bronze', 'silver', 'quarantine', 'reconciliation'] as const).map((art) => (
                          <Button
                            key={art}
                            type="button"
                            size="sm"
                            variant="secondary"
                            disabled={!pipelineStatus.artifacts[art] || artifactLoading}
                            onClick={() => void handleLoadArtifact(art)}
                          >
                            Preview {art}
                          </Button>
                        ))}
                      </div>

                      {artifactPreview && (
                        <div className="rounded border border-border bg-surface p-2">
                          <p className="mb-1 text-[11px] font-semibold uppercase text-text-primary">
                            {artifactPreview.name} preview
                          </p>
                          <pre className="max-h-48 overflow-auto text-[11px] text-text-secondary">
                            {JSON.stringify(artifactPreview.data, null, 2)}
                          </pre>
                        </div>
                      )}
                    </>
                  ) : (
                    <p className="text-text-secondary">Pipeline metadata unavailable.</p>
                  )}
                </div>
              )}
            </div>

            <div>
              <h3 className="mb-2 text-xs font-semibold text-text-primary">Staged Records</h3>
              {recordsLoading ? (
                <LoadingSkeleton className="h-24 w-full" />
              ) : importRecords.length === 0 ? (
                <p className="text-xs text-text-secondary">No row-level import records found.</p>
              ) : (
                <ul className="divide-y divide-border text-xs">
                  {importRecords.map((rec) => (
                    <li key={rec.id} className="py-2.5">
                      <div className="flex items-center justify-between">
                        <span className="font-medium">Row #{rec.source_row_number}</span>
                        <FinancialStatusIndicator label={rec.validation_status} tone="neutral" />
                      </div>
                      <p className="mt-1 font-mono text-[11px] text-text-secondary">
                        {rec.record_fingerprint.slice(0, 16)}…
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}
