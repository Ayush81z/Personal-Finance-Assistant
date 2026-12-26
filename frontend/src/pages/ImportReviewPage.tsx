import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  Check,
  CheckCircle2,
  Edit3,
  Eye,
  Link2,
  RotateCcw,
  X,
} from 'lucide-react';
import { useNavigate, useParams } from 'react-router-dom';
import { formatApiErrorMessage } from '@/api/errors';
import { importsApi } from '@/api/imports.api';
import type {
  ImportApprovalResponse,
  ImportAuditEntryResponse,
  ImportBatchReviewDetail,
  ImportPreviewResponse,
  ImportRecordReviewItem,
} from '@/api/types';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { Dialog, Drawer } from '@/components/shared/Dialog';
import { FilterControl } from '@/components/shared/FilterControl';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { Pagination } from '@/components/shared/Pagination';
import { SearchField } from '@/components/shared/SearchField';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { ProcessingLifecycleTimeline } from '@/features/ingestion/ProcessingLifecycleTimeline';
import { formatCurrency, formatShortDate } from '@/lib/currency';

const TXN_TYPE_OPTIONS = [
  { value: 'income', label: 'Income' },
  { value: 'essential_expense', label: 'Essential expense' },
  { value: 'discretionary_expense', label: 'Discretionary expense' },
  { value: 'recurring_commitment', label: 'Recurring commitment' },
  { value: 'internal_transfer', label: 'Internal transfer' },
  { value: 'investment_allocation', label: 'Investment allocation' },
  { value: 'investment_withdrawal', label: 'Investment withdrawal' },
  { value: 'credit_card_repayment', label: 'Credit card repayment' },
  { value: 'debt_repayment', label: 'Debt / loan repayment' },
  { value: 'refund', label: 'Refund' },
];

export function ImportReviewPage() {
  const { importId } = useParams<{ importId: string }>();
  const navigate = useNavigate();
  const { pushToast } = useToast();
  const {
    accounts,
    categories,
    loadOverviewData,
    loadTwinData,
    loadTransactionsData,
    loadSourcesData,
    loadDocumentsData,
  } = useFinancialStore();

  const [detail, setDetail] = useState<ImportBatchReviewDetail | null>(null);
  const [audits, setAudits] = useState<ImportAuditEntryResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [statusFilter, setStatusFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const pageSize = 20;

  const [editingRecord, setEditingRecord] = useState<ImportRecordReviewItem | null>(null);
  const [corrDate, setCorrDate] = useState('');
  const [corrDesc, setCorrDesc] = useState('');
  const [corrAmount, setCorrAmount] = useState('');
  const [corrDirection, setCorrDirection] = useState<'credit' | 'debit' | ''>('');
  const [corrType, setCorrType] = useState('');
  const [corrAccountId, setCorrAccountId] = useState('');
  const [corrCategoryId, setCorrCategoryId] = useState('');
  const [corrPrincipal, setCorrPrincipal] = useState('');
  const [corrInterest, setCorrInterest] = useState('');
  const [corrRef, setCorrRef] = useState('');
  const [corrNotes, setCorrNotes] = useState('');
  const [savingCorrection, setSavingCorrection] = useState(false);

  const [dupResolution, setDupResolution] = useState<
    'keep_separate' | 'link_existing' | 'skip_duplicate' | 'merge_transfer'
  >('link_existing');
  const [dupMatchTxnId, setDupMatchTxnId] = useState('');

  const [previewOpen, setPreviewOpen] = useState(false);
  const [preview, setPreview] = useState<ImportPreviewResponse | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [approving, setApproving] = useState(false);
  const [approvalResult, setApprovalResult] = useState<ImportApprovalResponse | null>(null);

  const [reverseOpen, setReverseOpen] = useState(false);
  const [reverseReason, setReverseReason] = useState('');
  const [reversing, setReversing] = useState(false);

  const fetchReview = useCallback(async () => {
    if (!importId) return;
    setLoading(true);
    setError(null);
    try {
      const [rev, auditRows] = await Promise.all([
        importsApi.getReview(importId),
        importsApi.listAudits(importId),
      ]);
      setDetail(rev);
      setAudits(auditRows);
    } catch (err) {
      setError(formatApiErrorMessage(err, 'Unable to load import review batch.'));
    } finally {
      setLoading(false);
    }
  }, [importId]);

  useEffect(() => {
    void fetchReview();
  }, [fetchReview]);

  const filteredRecords = useMemo(() => {
    if (!detail) return [];
    const q = search.trim().toLowerCase();
    return detail.records.filter((r) => {
      if (statusFilter !== 'all' && r.validation_status !== statusFilter) return false;
      if (q) {
        const effDesc = String(r.effective_payload.description ?? '').toLowerCase();
        const rawStr = JSON.stringify(r.raw_payload).toLowerCase();
        if (!effDesc.includes(q) && !rawStr.includes(q)) return false;
      }
      return true;
    });
  }, [detail, statusFilter, search]);

  const totalPages = Math.max(1, Math.ceil(filteredRecords.length / pageSize));
  const pagedRecords = useMemo(() => {
    const start = (page - 1) * pageSize;
    return filteredRecords.slice(start, start + pageSize);
  }, [filteredRecords, page]);

  const openCorrectionDrawer = (rec: ImportRecordReviewItem) => {
    setEditingRecord(rec);
    const eff = rec.effective_payload;
    setCorrDate(String(eff.transaction_date ?? ''));
    setCorrDesc(String(eff.description ?? eff.description_clean ?? ''));
    setCorrAmount(eff.amount != null ? String(eff.amount) : '');
    setCorrDirection(
      eff.direction === 'credit' || eff.direction === 'debit' ? eff.direction : '',
    );
    setCorrType(String(eff.transaction_type ?? ''));
    setCorrAccountId(rec.assigned_account_id ?? String(eff.account_id ?? ''));
    setCorrCategoryId(rec.assigned_category_id ?? String(eff.category_id ?? ''));
    setCorrPrincipal(eff.principal_amount != null ? String(eff.principal_amount) : '');
    setCorrInterest(eff.interest_amount != null ? String(eff.interest_amount) : '');
    setCorrRef(String(eff.external_reference ?? eff.reference ?? ''));
    setCorrNotes(rec.review_notes ?? '');
    setDupMatchTxnId(
      rec.matched_transaction_id ?? rec.reconciliation_matches[0]?.transaction_id ?? '',
    );
    setDupResolution(rec.duplicate_resolution ?? 'link_existing');
  };

  const handleSaveCorrection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importId || !editingRecord) return;
    setSavingCorrection(true);
    try {
      await importsApi.correctRecord(importId, editingRecord.id, {
        transaction_date: corrDate || null,
        description: corrDesc || null,
        amount: corrAmount || null,
        direction: corrDirection || null,
        transaction_type: corrType || null,
        account_id: corrAccountId || null,
        category_id: corrCategoryId || null,
        principal_amount: corrPrincipal || null,
        interest_amount: corrInterest || null,
        external_reference: corrRef || null,
        review_notes: corrNotes || null,
      });
      pushToast({ title: 'Record updated & revalidated', tone: 'positive' });
      setEditingRecord(null);
      await fetchReview();
    } catch (err) {
      pushToast({
        title: 'Correction failed',
        description: formatApiErrorMessage(err, 'Unable to update record.'),
        tone: 'negative',
      });
    } finally {
      setSavingCorrection(false);
    }
  };

  const handleResolveDuplicate = async () => {
    if (!importId || !editingRecord) return;
    setSavingCorrection(true);
    try {
      await importsApi.resolveDuplicate(importId, editingRecord.id, {
        resolution: dupResolution,
        matched_transaction_id:
          dupResolution === 'link_existing' || dupResolution === 'merge_transfer'
            ? dupMatchTxnId || null
            : null,
        notes: corrNotes || null,
      });
      pushToast({ title: 'Duplicate resolution saved', tone: 'positive' });
      setEditingRecord(null);
      await fetchReview();
    } catch (err) {
      pushToast({
        title: 'Resolution failed',
        description: formatApiErrorMessage(err, 'Unable to resolve duplicate.'),
        tone: 'negative',
      });
    } finally {
      setSavingCorrection(false);
    }
  };

  const handleDecide = async (recordId: string, decision: 'approved' | 'excluded') => {
    if (!importId) return;
    try {
      await importsApi.decideRecord(importId, recordId, { decision });
      await fetchReview();
    } catch (err) {
      pushToast({
        title: 'Action blocked',
        description: formatApiErrorMessage(err, 'Unable to update record decision.'),
        tone: 'negative',
      });
    }
  };

  const handleBulkDecide = async (decision: 'approved' | 'excluded') => {
    if (!importId) return;
    try {
      const updated = await importsApi.bulkDecide(importId, {
        decision,
        only_eligible: true,
      });
      setDetail(updated);
      pushToast({
        title: decision === 'approved' ? 'Eligible records approved' : 'Records excluded',
        tone: 'positive',
      });
    } catch (err) {
      pushToast({
        title: 'Bulk action failed',
        description: formatApiErrorMessage(err, 'Unable to perform bulk decision.'),
        tone: 'negative',
      });
    }
  };

  const handleOpenPreview = async () => {
    if (!importId) return;
    setPreviewOpen(true);
    setPreviewLoading(true);
    setApprovalResult(null);
    try {
      const p = await importsApi.preview(importId);
      setPreview(p);
    } catch (err) {
      pushToast({
        title: 'Preview failed',
        description: formatApiErrorMessage(err, 'Unable to generate import preview.'),
        tone: 'negative',
      });
      setPreviewOpen(false);
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleApproveImport = async () => {
    if (!importId || !preview) return;
    setApproving(true);
    try {
      const res = await importsApi.approve(importId, {
        expected_review_version: preview.review_version,
        idempotency_key: `ui-approve-${importId}-v${preview.review_version}`,
      });
      setApprovalResult(res);
      pushToast({
        title: 'Import approved & loaded',
        description: `${res.created_records_count} record(s) created, ${res.linked_evidence_count} linked.`,
        tone: res.verification_status === 'verified' ? 'positive' : 'warning',
      });
      await Promise.all([
        fetchReview(),
        loadOverviewData('monthly', true),
        loadTwinData(true),
        loadTransactionsData(),
        loadSourcesData(),
        loadDocumentsData(),
      ]);
    } catch (err) {
      pushToast({
        title: 'Approval failed',
        description: formatApiErrorMessage(err, 'Unable to approve import.'),
        tone: 'negative',
      });
    } finally {
      setApproving(false);
    }
  };

  const handleReverseImport = async () => {
    if (!importId) return;
    setReversing(true);
    try {
      const res = await importsApi.reverse(importId, {
        reason: reverseReason.trim() || 'User-initiated reversal',
      });
      setReverseOpen(false);
      setReverseReason('');
      pushToast({
        title: 'Import reversed',
        description: `${res.reversed_records_count} created record(s) removed.`,
        tone: 'positive',
      });
      await Promise.all([
        fetchReview(),
        loadOverviewData('monthly', true),
        loadTwinData(true),
        loadTransactionsData(),
        loadSourcesData(),
        loadDocumentsData(),
      ]);
    } catch (err) {
      pushToast({
        title: 'Reversal blocked',
        description: formatApiErrorMessage(err, 'Unable to reverse import.'),
        tone: 'negative',
      });
    } finally {
      setReversing(false);
    }
  };

  if (loading && !detail) return <LoadingSkeleton className="h-48 w-full" />;
  if (error && !detail) {
    return (
      <ErrorState
        title="Unable to load import review"
        description={error}
        onRetry={() => {
          void fetchReview();
        }}
      />
    );
  }
  if (!detail) return null;

  const isMutable = !['completed', 'importing', 'reversed'].includes(detail.processing_status);
  const canReverse = ['completed', 'partially_completed'].includes(detail.processing_status);

  const columns: DataTableColumn<ImportRecordReviewItem>[] = [
    {
      key: 'row',
      header: 'Row / Source',
      render: (r) => {
        const pageNo = r.raw_payload.source_page ?? r.transformed_payload?.source_page;
        return (
          <div>
            <p className="font-mono text-xs font-medium text-text-primary">#{r.source_row_number}</p>
            <p className="text-[11px] text-text-secondary">
              {pageNo ? `Page ${String(pageNo)}` : 'Row ref'}
            </p>
          </div>
        );
      },
    },
    {
      key: 'values',
      header: 'Effective vs Original',
      render: (r) => {
        const eff = r.effective_payload;
        const amt = eff.amount != null ? Number(eff.amount) : null;
        return (
          <div className="space-y-0.5">
            <p className="font-medium text-text-primary">
              {String(eff.description ?? eff.description_clean ?? 'Unlabelled record')}
            </p>
            <p className="text-[11px] text-text-secondary">
              {eff.transaction_date ? String(eff.transaction_date) : 'No date'} ·{' '}
              {amt !== null && !Number.isNaN(amt)
                ? `${eff.direction === 'credit' ? '+' : '-'}${formatCurrency(Math.round(amt * 100), 'INR')}`
                : 'No amount'}
              {r.user_corrections && (
                <span className="ml-1.5 rounded bg-accent-subtle px-1 py-0.5 text-[10px] font-medium text-accent">
                  Edited
                </span>
              )}
            </p>
            {r.validation_errors?.codes && r.validation_errors.codes.length > 0 && (
              <p className="text-[11px] text-negative">
                {r.validation_errors.codes.join(', ')}
              </p>
            )}
            {r.reconciliation_matches.length > 0 && (
              <p className="flex items-center gap-1 text-[11px] text-accent">
                <Link2 className="h-3 w-3" aria-hidden="true" />
                {r.reconciliation_matches[0]?.match_type.replace(/_/g, ' ')}
              </p>
            )}
          </div>
        );
      },
    },
    {
      key: 'account',
      header: 'Account & Category',
      render: (r) => {
        const accId = r.assigned_account_id ?? (r.effective_payload.account_id as string | undefined);
        const catId = r.assigned_category_id ?? (r.effective_payload.category_id as string | undefined);
        const acc = accounts.find((a) => a.id === accId);
        const cat = categories.find((c) => c.id === catId);
        return (
          <div className="text-xs">
            <p className={acc ? 'text-text-primary' : 'text-warning'}>
              {acc ? acc.name : 'Unassigned account'}
            </p>
            <p className="text-[11px] text-text-secondary">
              {cat ? cat.name : String(r.effective_payload.transaction_type ?? 'Auto type')}
            </p>
          </div>
        );
      },
    },
    {
      key: 'validation',
      header: 'Validation',
      render: (r) => {
        const tone =
          r.validation_status === 'accepted'
            ? 'positive'
            : r.validation_status === 'rejected'
              ? 'negative'
              : 'warning';
        return <FinancialStatusIndicator label={r.validation_status} tone={tone} />;
      },
    },
    {
      key: 'decision',
      header: 'Decision',
      render: (r) => {
        const tone =
          r.review_decision === 'approved' ||
          r.review_decision === 'loaded' ||
          r.review_decision === 'matched_existing'
            ? 'positive'
            : r.review_decision === 'excluded' || r.review_decision === 'reversed'
              ? 'neutral'
              : 'warning';
        return <FinancialStatusIndicator label={r.review_decision} tone={tone} />;
      },
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) => (
        <div className="flex items-center gap-1">
          {isMutable && (
            <>
              <Button
                type="button"
                size="sm"
                variant="secondary"
                onClick={() => openCorrectionDrawer(r)}
                title="Edit or resolve duplicate"
              >
                <Edit3 className="h-3.5 w-3.5" />
              </Button>
              <Button
                type="button"
                size="sm"
                variant="secondary"
                onClick={() => void handleDecide(r.id, 'approved')}
                title="Approve record"
              >
                <Check className="h-3.5 w-3.5 text-positive" />
              </Button>
              <Button
                type="button"
                size="sm"
                variant="secondary"
                onClick={() => void handleDecide(r.id, 'excluded')}
                title="Exclude record"
              >
                <X className="h-3.5 w-3.5 text-negative" />
              </Button>
            </>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Import Review · ${detail.original_filename ?? detail.id.slice(0, 8)}`}
        description={`Batch v${detail.review_version} · ${detail.document_type ?? 'document'} · Status: ${detail.processing_status}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" variant="secondary" onClick={() => navigate('/data-sources')}>
              <ArrowLeft className="mr-1.5 h-4 w-4" aria-hidden="true" />
              Data Sources
            </Button>
            {canReverse && (
              <Button type="button" variant="secondary" onClick={() => setReverseOpen(true)}>
                <RotateCcw className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Reverse Import
              </Button>
            )}
            {isMutable && (
              <Button type="button" onClick={() => void handleOpenPreview()}>
                <Eye className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Preview & Approve
              </Button>
            )}
          </div>
        }
      />

      {['uploaded', 'pending_extraction', 'queued', 'extracting', 'extracted', 'transforming', 'failed'].includes(
        detail.processing_status,
      ) && (
        <ProcessingLifecycleTimeline
          importBatchId={detail.id}
          initialStatus={detail.processing_status}
          onStatusChange={(b) => {
            if (b.processing_status !== detail.processing_status) {
              void fetchReview();
            }
          }}
        />
      )}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div className="rounded-lg border border-border bg-surface p-3">
          <p className="text-xs text-text-secondary">Total records</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-text-primary">
            {detail.total_records}
          </p>
        </div>
        <div className="rounded-lg border border-border bg-surface p-3">
          <p className="text-xs text-text-secondary">Accepted</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-positive">
            {detail.accepted_records}
          </p>
        </div>
        <div className="rounded-lg border border-border bg-surface p-3">
          <p className="text-xs text-text-secondary">Duplicates / Review</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-warning">
            {detail.duplicate_records + detail.review_required_records}
          </p>
        </div>
        <div className="rounded-lg border border-border bg-surface p-3">
          <p className="text-xs text-text-secondary">Rejected</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-negative">
            {detail.rejected_records}
          </p>
        </div>
        <div className="rounded-lg border border-border bg-surface p-3">
          <p className="text-xs text-text-secondary">Reconciliation</p>
          <p className="mt-1 text-sm font-semibold text-text-primary">
            {detail.reconciliation_status.replace(/_/g, ' ')}
          </p>
        </div>
      </div>

      <section className="space-y-3 rounded-lg border border-border bg-surface p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <SearchField
              value={search}
              onChange={(v) => {
                setSearch(v);
                setPage(1);
              }}
              placeholder="Search description or raw row…"
            />
            <FilterControl
              label="Status"
              value={statusFilter}
              onChange={(v) => {
                setStatusFilter(v);
                setPage(1);
              }}
              options={[
                { value: 'all', label: 'All statuses' },
                { value: 'accepted', label: 'Accepted' },
                { value: 'duplicate', label: 'Duplicate' },
                { value: 'review_required', label: 'Review required' },
                { value: 'rejected', label: 'Rejected' },
              ]}
            />
          </div>
          {isMutable && (
            <div className="flex items-center gap-2">
              <Button type="button" size="sm" variant="secondary" onClick={() => void handleBulkDecide('approved')}>
                Approve all eligible
              </Button>
              <Button type="button" size="sm" variant="secondary" onClick={() => void handleBulkDecide('excluded')}>
                Exclude all
              </Button>
            </div>
          )}
        </div>

        {pagedRecords.length === 0 ? (
          <EmptyState
            title="No staged records match"
            description="Adjust your search or status filter."
          />
        ) : (
          <div className="space-y-3">
            <DataTable
              caption="Staged import records"
              columns={columns}
              rows={pagedRecords}
              getRowKey={(r) => r.id}
            />
            <Pagination
              page={page}
              totalPages={totalPages}
              totalItems={filteredRecords.length}
              onPageChange={setPage}
            />
          </div>
        )}
      </section>

      {audits.length > 0 && (
        <section className="space-y-3 rounded-lg border border-border bg-surface p-4">
          <h2 className="text-sm font-semibold text-text-primary">Import Approval & Verification History</h2>
          <div className="space-y-2">
            {audits.map((a) => (
              <div
                key={a.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-bg px-3 py-2 text-xs"
              >
                <div>
                  <span className="font-semibold text-text-primary uppercase">{a.action}</span>{' '}
                  <span className="text-text-secondary">
                    · v{a.review_version} · {formatShortDate(a.created_at)}
                  </span>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-text-secondary">
                    Created: {String(a.actual_impact.created_records_count ?? 0)} · Net cash delta:{' '}
                    {String(a.actual_impact.cash_delta ?? '0.00')}
                  </span>
                  <FinancialStatusIndicator
                    label={a.verification_status}
                    tone={
                      a.verification_status === 'verified'
                        ? 'positive'
                        : a.verification_status === 'discrepancy_detected'
                          ? 'warning'
                          : 'neutral'
                    }
                  />
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Record Correction & Duplicate Resolution Drawer */}
      <Drawer
        open={editingRecord !== null}
        onOpenChange={(o) => !o && setEditingRecord(null)}
        title={editingRecord ? `Review Row #${editingRecord.source_row_number}` : 'Review Record'}
        description="Original extracted evidence is preserved separately from your corrections."
      >
        {editingRecord && (
          <div className="space-y-4">
            <div className="rounded-md border border-border bg-bg p-3 text-xs">
              <p className="font-semibold text-text-primary">Original Extracted Values</p>
              <pre className="mt-1 max-h-28 overflow-auto text-[11px] text-text-secondary">
                {JSON.stringify(editingRecord.raw_payload, null, 2)}
              </pre>
            </div>

            {editingRecord.reconciliation_matches.length > 0 && (
              <div className="space-y-2 rounded-md border border-accent/30 bg-accent-subtle/40 p-3 text-xs">
                <p className="font-semibold text-text-primary">Reconciliation Matches in Ledger</p>
                <div className="space-y-1">
                  {editingRecord.reconciliation_matches.map((m) => (
                    <div key={m.transaction_id} className="flex justify-between gap-2">
                      <span>
                        {m.match_type.replace(/_/g, ' ')} · {m.description} ({m.transaction_date})
                      </span>
                      <span className="font-mono font-medium">{m.amount}</span>
                    </div>
                  ))}
                </div>
                <div className="grid gap-2 pt-2 sm:grid-cols-2">
                  <select
                    value={dupResolution}
                    onChange={(e) =>
                      setDupResolution(
                        e.target.value as
                          | 'keep_separate'
                          | 'link_existing'
                          | 'skip_duplicate'
                          | 'merge_transfer',
                      )
                    }
                    className="rounded-md border border-border bg-surface px-2 py-1.5 text-xs"
                  >
                    <option value="link_existing">Link as evidence to existing</option>
                    <option value="skip_duplicate">Skip duplicate (exclude)</option>
                    <option value="keep_separate">Keep as separate transaction</option>
                    <option value="merge_transfer">Mark as internal transfer</option>
                  </select>
                  <Button
                    type="button"
                    size="sm"
                    disabled={savingCorrection}
                    onClick={() => void handleResolveDuplicate()}
                  >
                    Apply Resolution
                  </Button>
                </div>
              </div>
            )}

            <form onSubmit={handleSaveCorrection} className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-medium text-text-primary">Date</label>
                  <input
                    type="date"
                    value={corrDate}
                    onChange={(e) => setCorrDate(e.target.value)}
                    className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-text-primary">Amount</label>
                  <input
                    type="number"
                    step="0.01"
                    value={corrAmount}
                    onChange={(e) => setCorrAmount(e.target.value)}
                    className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-1.5 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-text-primary">Description</label>
                <input
                  type="text"
                  value={corrDesc}
                  onChange={(e) => setCorrDesc(e.target.value)}
                  className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-1.5 text-sm"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-medium text-text-primary">Direction</label>
                  <select
                    value={corrDirection}
                    onChange={(e) => setCorrDirection(e.target.value as 'credit' | 'debit' | '')}
                    className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-1.5 text-sm"
                  >
                    <option value="">Select…</option>
                    <option value="credit">Credit (Inflow)</option>
                    <option value="debit">Debit (Outflow)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-text-primary">Transaction type</label>
                  <select
                    value={corrType}
                    onChange={(e) => setCorrType(e.target.value)}
                    className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-1.5 text-sm"
                  >
                    <option value="">Auto infer</option>
                    {TXN_TYPE_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-medium text-text-primary">Financial Account</label>
                  <select
                    value={corrAccountId}
                    onChange={(e) => setCorrAccountId(e.target.value)}
                    className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-1.5 text-sm"
                  >
                    <option value="">Select account…</option>
                    {accounts
                      .filter((a) => !a.archived)
                      .map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.name}
                        </option>
                      ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-text-primary">Category</label>
                  <select
                    value={corrCategoryId}
                    onChange={(e) => setCorrCategoryId(e.target.value)}
                    className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-1.5 text-sm"
                  >
                    <option value="">Uncategorised</option>
                    {categories.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {corrType === 'debt_repayment' && (
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="block text-xs font-medium text-text-primary">Principal</label>
                    <input
                      type="number"
                      step="0.01"
                      value={corrPrincipal}
                      onChange={(e) => setCorrPrincipal(e.target.value)}
                      className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-text-primary">Interest</label>
                    <input
                      type="number"
                      step="0.01"
                      value={corrInterest}
                      onChange={(e) => setCorrInterest(e.target.value)}
                      className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-1.5 text-sm"
                    />
                  </div>
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-text-primary">Notes</label>
                <input
                  type="text"
                  value={corrNotes}
                  onChange={(e) => setCorrNotes(e.target.value)}
                  className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-1.5 text-sm"
                />
              </div>

              <div className="flex justify-end gap-2 border-t border-border pt-3">
                <Button type="button" variant="secondary" onClick={() => setEditingRecord(null)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={savingCorrection}>
                  {savingCorrection ? 'Saving…' : 'Save & Revalidate'}
                </Button>
              </div>
            </form>
          </div>
        )}
      </Drawer>

      {/* Preview & Approval Dialog */}
      <Dialog
        open={previewOpen}
        onOpenChange={setPreviewOpen}
        title="Financial Import Preview & Approval"
        description="Review expected ledger impact before committing to PostgreSQL."
      >
        {previewLoading ? (
          <LoadingSkeleton className="h-32 w-full" />
        ) : approvalResult ? (
          <div className="space-y-4">
            <div className="flex items-start gap-2 rounded-md border border-positive/30 bg-positive/10 p-3 text-xs">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-positive" aria-hidden="true" />
              <div>
                <p className="font-semibold text-text-primary">
                  Import {approvalResult.processing_status} · Outcome: {approvalResult.verification_status}
                </p>
                <p className="mt-0.5 text-text-secondary">
                  Created {approvalResult.created_records_count} record(s), linked{' '}
                  {approvalResult.linked_evidence_count} existing event(s).
                </p>
              </div>
            </div>
            <div className="rounded-md border border-border bg-bg p-3 text-xs space-y-1">
              <p className="font-semibold text-text-primary">Digital Twin Outcome Verification</p>
              <p className="text-text-secondary">
                Expected cash delta: {String(approvalResult.verification_report.expected_cash_delta ?? '0.00')} ·
                Actual cash delta: {String(approvalResult.verification_report.actual_cash_delta ?? '0.00')}
              </p>
              <p className="text-text-secondary">
                Post-import Net Worth: {String(approvalResult.verification_report.post_net_worth ?? '0.00')}
              </p>
            </div>
            <div className="flex justify-end">
              <Button type="button" onClick={() => setPreviewOpen(false)}>
                Done
              </Button>
            </div>
          </div>
        ) : preview ? (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-3">
              <div className="rounded-md border border-border bg-bg p-2.5">
                <p className="text-text-secondary">New records</p>
                <p className="font-semibold text-text-primary">{preview.selected_for_import.length}</p>
              </div>
              <div className="rounded-md border border-border bg-bg p-2.5">
                <p className="text-text-secondary">Linked evidence</p>
                <p className="font-semibold text-text-primary">{preview.matched_existing.length}</p>
              </div>
              <div className="rounded-md border border-border bg-bg p-2.5">
                <p className="text-text-secondary">Excluded / Pending</p>
                <p className="font-semibold text-text-primary">
                  {preview.excluded_or_skipped.length} / {preview.unresolved_records.length}
                </p>
              </div>
            </div>

            <div className="rounded-md border border-border bg-bg p-3 text-xs space-y-1">
              <p className="font-semibold text-text-primary">Expected Financial Impact</p>
              <p className="text-text-secondary">
                Cash: {String(preview.expected_financial_impact.cash_delta)} · Income:{' '}
                {String(preview.expected_financial_impact.income_delta)} · Expense:{' '}
                {String(preview.expected_financial_impact.expense_delta)} · Net Worth:{' '}
                {String(preview.expected_financial_impact.net_worth_delta)}
              </p>
            </div>

            {preview.blocking_reasons.length > 0 && (
              <div className="flex items-start gap-2 rounded-md border border-negative/30 bg-negative/10 p-3 text-xs text-negative">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <ul className="list-disc pl-4 space-y-0.5">
                  {preview.blocking_reasons.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="flex justify-end gap-2 border-t border-border pt-3">
              <Button type="button" variant="secondary" onClick={() => setPreviewOpen(false)}>
                Cancel
              </Button>
              <Button
                type="button"
                disabled={!preview.can_approve || approving}
                onClick={() => void handleApproveImport()}
              >
                {approving ? 'Importing…' : `Confirm & Import (v${preview.review_version})`}
              </Button>
            </div>
          </div>
        ) : null}
      </Dialog>

      {/* Reversal Dialog */}
      <Dialog
        open={reverseOpen}
        onOpenChange={setReverseOpen}
        title="Reverse Approved Import"
        description="This removes only records created by this import and recalculates your Digital Twin."
      >
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-text-primary">Reason (optional)</label>
            <input
              type="text"
              value={reverseReason}
              onChange={(e) => setReverseReason(e.target.value)}
              placeholder="e.g. Wrong account selected"
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setReverseOpen(false)}>
              Cancel
            </Button>
            <Button
              type="button"
              disabled={reversing}
              onClick={() => void handleReverseImport()}
            >
              {reversing ? 'Reversing…' : 'Confirm Reversal'}
            </Button>
          </div>
        </div>
      </Dialog>
    </div>
  );
}
