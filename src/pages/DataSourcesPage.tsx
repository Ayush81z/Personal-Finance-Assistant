import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Archive, ArrowRight, CheckCircle2, Eye, Upload } from 'lucide-react';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { ConfirmDialog, Drawer } from '@/components/shared/Dialog';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { useToast } from '@/components/shared/Toast';
import { Tooltip } from '@/components/shared/Tooltip';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import { formatShortDate } from '@/lib/currency';
import { PLANNED_ETL_STAGES } from '@/types/etl';
import type { DataSource, FinancialStatusTone, ImportJob } from '@/types/financial';

const SOURCE_TYPE_LABEL: Record<DataSource['sourceType'], string> = {
  bank_csv: 'Bank account CSV',
  payslip_pdf: 'Payslip PDF',
  tax_portal: 'Tax portal record',
  investment_statement: 'Investment statement',
  manual_records: 'Manual declaration',
};

const JOB_STATUS_META: Record<
  ImportJob['status'],
  { label: string; tone: FinancialStatusTone }
> = {
  uploaded: { label: 'Uploaded', tone: 'neutral' },
  awaiting_review: { label: 'Awaiting review', tone: 'warning' },
  completed: { label: 'Completed', tone: 'positive' },
  partially_completed: { label: 'Partially completed', tone: 'warning' },
  failed: { label: 'Failed', tone: 'negative' },
};

export function DataSourcesPage() {
  const {
    dataSources,
    importJobs,
    transactions,
    documents,
    getOverviewSummary,
    updateDataSource,
  } = useFinancialStore();
  const { pushToast } = useToast();

  const [uploadOpen, setUploadOpen] = useState(false);
  const [inspectSource, setInspectSource] = useState<DataSource | null>(null);
  const [inspectJob, setInspectJob] = useState<ImportJob | null>(null);
  const [archiveTarget, setArchiveTarget] = useState<DataSource | null>(null);

  const summary = useMemo(() => getOverviewSummary('fy'), [getOverviewSummary]);
  const activeSources = useMemo(
    () => dataSources.filter((s) => !s.archived),
    [dataSources],
  );
  const needsReviewCount = useMemo(
    () => transactions.filter((t) => t.reviewStatus === 'needs_review').length,
    [transactions],
  );
  const missingDocsCount = useMemo(
    () => documents.filter((d) => !d.archived && d.status === 'missing').length,
    [documents],
  );

  const sourceColumns: DataTableColumn<DataSource>[] = [
    {
      key: 'name',
      header: 'Source Name',
      render: (row) => (
        <div>
          <p className="font-medium text-text-primary">{row.name}</p>
          <p className="text-xs text-text-secondary">{row.associatedAccount ?? 'Central profile'}</p>
        </div>
      ),
    },
    {
      key: 'category',
      header: 'Category',
      render: (row) => (
        <span className="text-xs text-text-secondary">{SOURCE_TYPE_LABEL[row.sourceType]}</span>
      ),
    },
    {
      key: 'period',
      header: 'Available Period',
      render: (row) => (
        <span className="text-xs text-text-secondary">{row.availablePeriod ?? 'Dec 2026'}</span>
      ),
    },
    {
      key: 'freshness',
      header: 'Last Import & Freshness',
      render: (row) => (
        <div className="text-xs">
          <p className="tabular-nums text-text-primary">{formatShortDate(row.lastImportAt)}</p>
          <p className="text-text-secondary">{row.freshnessLabel ?? 'Synced'}</p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => (
        <FinancialStatusIndicator
          label={
            row.processingStatus === 'ready'
              ? 'Ready'
              : row.processingStatus === 'pending_review'
                ? 'Needs review'
                : 'Error'
          }
          tone={
            row.processingStatus === 'ready'
              ? 'positive'
              : row.processingStatus === 'pending_review'
                ? 'warning'
                : 'negative'
          }
        />
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (row) => (
        <div className="inline-flex items-center gap-1">
          <Tooltip content="Inspect source">
            <Button
              variant="ghost"
              size="sm"
              aria-label={`Inspect ${row.name}`}
              onClick={() => setInspectSource(row)}
            >
              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </Tooltip>
          <Button variant="secondary" size="sm" onClick={() => setUploadOpen(true)}>
            Import update
          </Button>
          <Tooltip content="Archive source">
            <Button
              variant="ghost"
              size="sm"
              aria-label={`Archive ${row.name}`}
              onClick={() => setArchiveTarget(row)}
            >
              <Archive className="h-3.5 w-3.5 text-text-secondary" aria-hidden="true" />
            </Button>
          </Tooltip>
        </div>
      ),
    },
  ];

  const jobColumns: DataTableColumn<ImportJob>[] = [
    {
      key: 'id',
      header: 'Import ID',
      render: (row) => <span className="font-mono text-xs text-text-secondary">{row.id}</span>,
    },
    {
      key: 'file',
      header: 'Uploaded Document',
      render: (row) => (
        <div>
          <p className="font-medium text-text-primary">{row.fileName}</p>
          <p className="text-xs text-text-secondary">{row.sourceName ?? row.sourceId}</p>
        </div>
      ),
    },
    {
      key: 'date',
      header: 'Import Date',
      render: (row) => (
        <span className="text-xs tabular-nums text-text-secondary">
          {formatShortDate(row.startedAt)}
        </span>
      ),
    },
    {
      key: 'counts',
      header: 'Records (Acc / Dup / Rev)',
      align: 'right',
      render: (row) => (
        <span className="text-xs tabular-nums text-text-primary">
          {row.recordsParsed} ({row.acceptedRecords ?? row.recordsParsed} / {row.duplicatesSkipped} /{' '}
          {row.reviewRequiredCount ?? 0})
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => {
        const meta = JOB_STATUS_META[row.status];
        return <FinancialStatusIndicator label={meta.label} tone={meta.tone} />;
      },
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Data Sources"
        description="Manage where your financial records originate, review import history, and monitor data completeness."
        meta={
          <>
            <FinancialStatusIndicator label="Client-Side Preview" tone="neutral" />
            <span aria-hidden="true">·</span>
            <span>PySpark & Airflow batch pipelines will connect in Stage 2</span>
          </>
        }
        actions={
          <Button variant="primary" size="md" onClick={() => setUploadOpen(true)}>
            <Upload className="h-4 w-4" aria-hidden="true" />
            Import statement
          </Button>
        }
      />

      {/* Derived Data Quality Summary */}
      <section
        aria-label="Data quality summary"
        className="grid gap-4 rounded-lg border border-border bg-surface p-4 shadow-xs sm:grid-cols-3"
      >
        <div>
          <p className="text-xs text-text-secondary">Derived Data Completeness</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-accent">
            {summary.dataCompletenessPercent}%
          </p>
          <p className="text-[11px] text-text-secondary">{summary.periodCoverageNote}</p>
        </div>
        <div>
          <p className="text-xs text-text-secondary">Transactions Requiring Review</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-text-primary">
            {needsReviewCount}
          </p>
          <Link to="/transactions" className="text-xs font-medium text-accent hover:underline">
            Review in Transactions
          </Link>
        </div>
        <div>
          <p className="text-xs text-text-secondary">Missing Supporting Documents</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-text-primary">
            {missingDocsCount}
          </p>
          <Link to="/documents" className="text-xs font-medium text-accent hover:underline">
            Resolve in Documents
          </Link>
        </div>
      </section>

      {/* Section 1: Financial Sources */}
      <section className="space-y-3">
        <div>
          <h2 className="text-base font-semibold text-text-primary">Financial Sources</h2>
          <p className="text-xs text-text-secondary">
            Origins of your accounts, payslips, and statements (balances live in Financial Digital Twin)
          </p>
        </div>
        <DataTable
          caption="Financial data sources"
          columns={sourceColumns}
          rows={activeSources}
          getRowKey={(s) => s.id}
        />
      </section>

      {/* Section 2: Import History */}
      <section className="space-y-3">
        <div>
          <h2 className="text-base font-semibold text-text-primary">Import History</h2>
          <p className="text-xs text-text-secondary">
            Click any import row to inspect accepted, duplicate, and review-required records
          </p>
        </div>
        <DataTable
          caption="Import history"
          columns={jobColumns}
          rows={importJobs}
          getRowKey={(j) => j.id}
          onRowClick={(j) => setInspectJob(j)}
        />
      </section>

      {/* Source Inspection Drawer */}
      <Drawer
        open={Boolean(inspectSource)}
        onOpenChange={(open) => {
          if (!open) setInspectSource(null);
        }}
        title={inspectSource?.name ?? 'Source Details'}
        description="Origin metadata and planned ingestion stages."
      >
        {inspectSource && (
          <div className="space-y-4 text-xs">
            <dl className="divide-y divide-border rounded-lg border border-border bg-surface px-4">
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Source type</dt>
                <dd className="font-medium text-text-primary">
                  {SOURCE_TYPE_LABEL[inspectSource.sourceType]}
                </dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Associated account / record</dt>
                <dd className="text-text-primary">{inspectSource.associatedAccount ?? '—'}</dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Available period</dt>
                <dd className="text-text-primary">{inspectSource.availablePeriod ?? '—'}</dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Records tracked</dt>
                <dd className="tabular-nums text-text-primary">{inspectSource.recordCount}</dd>
              </div>
            </dl>

            <div className="flex justify-between pt-2">
              <Link
                to="/transactions"
                onClick={() => setInspectSource(null)}
                className="inline-flex items-center gap-1 font-medium text-accent hover:underline"
              >
                <span>Review associated records</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>
          </div>
        )}
      </Drawer>

      {/* Import Job Inspection Drawer */}
      <Drawer
        open={Boolean(inspectJob)}
        onOpenChange={(open) => {
          if (!open) setInspectJob(null);
        }}
        title={`Import ${inspectJob?.id ?? ''}`}
        description="Processing summary, deduplication results, and pipeline stage readiness."
      >
        {inspectJob && (
          <div className="space-y-5 text-xs">
            <dl className="divide-y divide-border rounded-lg border border-border bg-surface px-4">
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Original document</dt>
                <dd className="font-medium text-text-primary">{inspectJob.fileName}</dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Records parsed</dt>
                <dd className="tabular-nums text-text-primary">{inspectJob.recordsParsed}</dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Accepted records</dt>
                <dd className="font-semibold tabular-nums text-positive">
                  {inspectJob.acceptedRecords ?? inspectJob.recordsParsed}
                </dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Duplicates skipped</dt>
                <dd className="tabular-nums text-text-primary">{inspectJob.duplicatesSkipped}</dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Requiring user review</dt>
                <dd className="tabular-nums text-warning">{inspectJob.reviewRequiredCount ?? 0}</dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Rejected records</dt>
                <dd className="tabular-nums text-text-primary">{inspectJob.rejectedCount ?? 0}</dd>
              </div>
            </dl>

            <div className="rounded-lg border border-border bg-bg p-3.5">
              <p className="font-semibold text-text-primary">
                Ingestion Pipeline Stages (Stage 1 Client Preview)
              </p>
              <ul className="mt-2 space-y-1.5 text-text-secondary">
                {PLANNED_ETL_STAGES.map((st) => (
                  <li key={st.stage} className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5">
                      <CheckCircle2 className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                      {st.label}
                    </span>
                    <span className="text-[11px]">
                      {st.status === 'simulated_ready' ? 'Client mock' : 'Planned (Stage 2)'}
                    </span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="flex justify-between pt-1">
              <Link
                to="/transactions"
                onClick={() => setInspectJob(null)}
                className="inline-flex items-center gap-1 font-medium text-accent hover:underline"
              >
                <span>Review records in Transactions</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
              <Link
                to="/documents"
                onClick={() => setInspectJob(null)}
                className="font-medium text-text-secondary hover:text-text-primary"
              >
                View in Documents
              </Link>
            </div>
          </div>
        )}
      </Drawer>

      <ConfirmDialog
        open={Boolean(archiveTarget)}
        onOpenChange={(open) => {
          if (!open) setArchiveTarget(null);
        }}
        title="Archive data source?"
        description={`Archive "${archiveTarget?.name}"? Existing imported transactions and documents will remain preserved.`}
        confirmLabel="Archive"
        destructive
        onConfirm={() => {
          if (!archiveTarget) return;
          updateDataSource(archiveTarget.id, { archived: true });
          pushToast({ title: 'Data source archived', tone: 'info' });
          setArchiveTarget(null);
        }}
      />

      <FinancialDocumentUploadDrawer
        open={uploadOpen}
        onOpenChange={setUploadOpen}
        entryPoint="transactions"
      />
    </div>
  );
}
