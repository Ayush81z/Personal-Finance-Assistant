import { useEffect, useMemo, useState } from 'react';
import { Archive, Download, Edit2, Link2, Plus, Trash2, Upload } from 'lucide-react';
import { documentsApi } from '@/api/documents.api';
import { formatApiErrorMessage } from '@/api/errors';
import type { BackendRecordLinkType, DocumentLinkResponse } from '@/api/types';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { Drawer } from '@/components/shared/Dialog';
import { FilterControl } from '@/components/shared/FilterControl';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { SearchField } from '@/components/shared/SearchField';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import {
  DOCUMENT_CATEGORY_OPTIONS,
  FinancialDocumentUploadDrawer,
} from '@/features/data-collection/FinancialDocumentUploadDrawer';
import { formatShortDate } from '@/lib/currency';
import type { DocumentCategory, FinancialDocument, ReviewStatus } from '@/types/financial';

export function DocumentsPage() {
  const {
    documents,
    documentsLoading,
    documentsError,
    loadDocumentsData,
    updateDocument,
    archiveDocument,
    createDocumentLink,
    removeDocumentLink,
  } = useFinancialStore();
  const { pushToast } = useToast();

  useEffect(() => {
    void loadDocumentsData();
  }, [loadDocumentsData]);

  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [uploadOpen, setUploadOpen] = useState(false);

  const [selectedDoc, setSelectedDoc] = useState<FinancialDocument | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const [editCategory, setEditCategory] = useState<DocumentCategory>('other');
  const [editStatus, setEditStatus] = useState<ReviewStatus>('needs_review');
  const [links, setLinks] = useState<DocumentLinkResponse[]>([]);
  const [linksLoading, setLinksLoading] = useState(false);
  const [linkType, setLinkType] = useState<BackendRecordLinkType>('transaction');
  const [linkRecordId, setLinkRecordId] = useState('');
  const [savingMeta, setSavingMeta] = useState(false);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return documents.filter((d) => {
      if (d.archived) return false;
      if (q && !d.title.toLowerCase().includes(q)) return false;
      if (categoryFilter !== 'all' && d.category !== categoryFilter) return false;
      if (statusFilter !== 'all' && d.status !== statusFilter) return false;
      return true;
    });
  }, [documents, search, categoryFilter, statusFilter]);

  const openInspector = async (doc: FinancialDocument) => {
    setSelectedDoc(doc);
    setEditTitle(doc.title);
    setEditCategory(doc.category);
    setEditStatus(doc.status === 'missing' ? 'needs_review' : doc.status);
    setLinks([]);
    setLinksLoading(true);
    try {
      const res = await documentsApi.listLinks(doc.id);
      setLinks(res);
    } catch {
      setLinks([]);
    } finally {
      setLinksLoading(false);
    }
  };

  const handleDownload = async (doc: FinancialDocument) => {
    try {
      const blob = await documentsApi.downloadBlob(doc.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = doc.title;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      pushToast({
        title: 'Download failed',
        description: formatApiErrorMessage(err, 'Unable to download document.'),
        tone: 'negative',
      });
    }
  };

  const handleSaveMetadata = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDoc || !editTitle.trim()) return;
    setSavingMeta(true);
    try {
      await updateDocument(selectedDoc.id, {
        originalFilename: editTitle.trim(),
        documentType: editCategory,
        verificationStatus: editStatus,
      });
      pushToast({
        title: 'Document updated',
        description: `${editTitle.trim()} saved as ${editStatus.replace('_', ' ')}.`,
        tone: 'positive',
      });
      setSelectedDoc((prev) =>
        prev
          ? { ...prev, title: editTitle.trim(), category: editCategory, status: editStatus }
          : null,
      );
    } catch (err) {
      pushToast({
        title: 'Update failed',
        description: formatApiErrorMessage(err),
        tone: 'negative',
      });
    } finally {
      setSavingMeta(false);
    }
  };

  const handleAddLink = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDoc || !linkRecordId.trim()) return;
    try {
      await createDocumentLink(selectedDoc.id, linkType, linkRecordId.trim());
      const refreshed = await documentsApi.listLinks(selectedDoc.id);
      setLinks(refreshed);
      setLinkRecordId('');
      pushToast({ title: 'Document linked', description: 'Association saved.', tone: 'positive' });
    } catch (err) {
      pushToast({
        title: 'Link failed',
        description: formatApiErrorMessage(err, 'Verify the target UUID belongs to your account.'),
        tone: 'negative',
      });
    }
  };

  const columns: DataTableColumn<FinancialDocument>[] = [
    {
      key: 'title',
      header: 'Document',
      render: (row) => (
        <div>
          <p className="font-medium text-text-primary">{row.title}</p>
          <p className="text-xs text-text-secondary">{row.fileSizeLabel}</p>
        </div>
      ),
    },
    {
      key: 'category',
      header: 'Category',
      render: (row) => (
        <span className="text-xs capitalize text-text-secondary">
          {row.category.replace(/_/g, ' ')}
        </span>
      ),
    },
    {
      key: 'period',
      header: 'Period',
      render: (row) => (
        <span className="text-xs text-text-secondary">{row.financialPeriod ?? '—'}</span>
      ),
    },
    {
      key: 'uploadedAt',
      header: 'Uploaded',
      render: (row) => (
        <span className="text-xs text-text-secondary tabular-nums">
          {formatShortDate(row.uploadedAt)}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => (
        <FinancialStatusIndicator
          label={
            row.status === 'verified'
              ? 'Verified'
              : row.status === 'corrected'
                ? 'Corrected'
                : 'Needs review'
          }
          tone={
            row.status === 'verified'
              ? 'positive'
              : row.status === 'corrected'
                ? 'accent'
                : 'warning'
          }
        />
      ),
    },
    {
      key: 'actions',
      header: '',
      align: 'right',
      render: (row) => (
        <div className="flex justify-end gap-1">
          <button
            type="button"
            aria-label={`Inspect ${row.title}`}
            onClick={(e) => {
              e.stopPropagation();
              void openInspector(row);
            }}
            className="rounded p-1 text-text-secondary hover:bg-surface-subtle hover:text-text-primary"
          >
            <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            aria-label={`Archive ${row.title}`}
            onClick={(e) => {
              e.stopPropagation();
              void archiveDocument(row.id).then(() =>
                pushToast({
                  title: 'Document archived',
                  description: `${row.title} archived; linked financial records remain preserved.`,
                  tone: 'info',
                }),
              );
            }}
            className="rounded p-1 text-text-secondary hover:bg-surface-subtle hover:text-negative"
          >
            <Archive className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Documents"
        description="PostgreSQL document metadata registry and record associations. Binary upload & OCR are deferred to Stage 3."
        actions={
          <Button variant="secondary" size="md" onClick={() => setUploadOpen(true)}>
            <Upload className="h-4 w-4" aria-hidden="true" />
            Upload document
          </Button>
        }
      />

      <div className="grid gap-3 rounded-lg border border-border bg-surface p-4 shadow-xs md:grid-cols-3">
        <SearchField
          value={search}
          onChange={setSearch}
          placeholder="Search document name..."
          ariaLabel="Search documents"
        />
        <FilterControl
          label="Category"
          value={categoryFilter}
          onChange={setCategoryFilter}
          options={[
            { value: 'all', label: 'All categories' },
            ...DOCUMENT_CATEGORY_OPTIONS.map((o) => ({ value: o.value, label: o.label })),
          ]}
        />
        <FilterControl
          label="Verification"
          value={statusFilter}
          onChange={setStatusFilter}
          options={[
            { value: 'all', label: 'All statuses' },
            { value: 'verified', label: 'Verified' },
            { value: 'needs_review', label: 'Needs review' },
          ]}
        />
      </div>

      <div className="rounded-lg border border-border bg-surface shadow-xs">
        {documentsLoading && documents.length === 0 ? (
          <div className="space-y-2 p-6">
            <LoadingSkeleton className="h-8 w-full" />
            <LoadingSkeleton className="h-8 w-full" />
          </div>
        ) : documentsError && documents.length === 0 ? (
          <ErrorState
            title="Unable to load documents"
            description={documentsError}
            onRetry={() => void loadDocumentsData()}
          />
        ) : filtered.length === 0 ? (
          <EmptyState
            title="No document metadata records"
            description="Persisted document metadata and record links will appear here once documents are ingested in Stage 3."
          />
        ) : (
          <DataTable
            caption="Financial documents"
            columns={columns}
            rows={filtered}
            getRowKey={(r) => r.id}
            onRowClick={(r) => void openInspector(r)}
          />
        )}
      </div>

      <Drawer
        open={Boolean(selectedDoc)}
        onOpenChange={(o) => !o && setSelectedDoc(null)}
        title={selectedDoc?.title ?? 'Document Details'}
        description="Edit metadata or manage links to existing PostgreSQL financial records."
      >
        {selectedDoc && (
          <div className="space-y-6">
            <form onSubmit={handleSaveMetadata} className="space-y-3">
              <div>
                <label htmlFor="doc-edit-title" className="block text-xs font-medium text-text-primary">
                  Filename
                </label>
                <input
                  id="doc-edit-title"
                  type="text"
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="doc-edit-cat" className="block text-xs font-medium text-text-primary">
                  Category
                </label>
                <select
                  id="doc-edit-cat"
                  value={editCategory}
                  onChange={(e) => setEditCategory(e.target.value as DocumentCategory)}
                  className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
                >
                  {DOCUMENT_CATEGORY_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>
                      {o.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="doc-edit-status" className="block text-xs font-medium text-text-primary">
                  Verification status
                </label>
                <select
                  id="doc-edit-status"
                  value={editStatus}
                  onChange={(e) => setEditStatus(e.target.value as ReviewStatus)}
                  className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
                >
                  <option value="needs_review">Needs review</option>
                  <option value="verified">Verified</option>
                  <option value="corrected">Corrected</option>
                </select>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button type="submit" size="sm" disabled={savingMeta}>
                  {savingMeta ? 'Saving...' : 'Save metadata'}
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() => void handleDownload(selectedDoc)}
                >
                  <Download className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                  Download
                </Button>
              </div>
            </form>

            <div className="border-t border-border pt-4">
              <h3 className="flex items-center gap-1.5 text-xs font-semibold text-text-primary">
                <Link2 className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                Linked Financial Records
              </h3>
              {linksLoading ? (
                <LoadingSkeleton className="mt-2 h-8 w-full" />
              ) : links.length === 0 ? (
                <p className="mt-2 text-xs text-text-secondary">No linked financial records.</p>
              ) : (
                <ul className="mt-2 divide-y divide-border text-xs">
                  {links.map((lnk) => (
                    <li key={lnk.id} className="flex items-center justify-between py-2">
                      <span>
                        <span className="font-medium capitalize">
                          {lnk.record_type.replace('_', ' ')}
                        </span>{' '}
                        · {lnk.record_id.slice(0, 8)}…
                      </span>
                      <button
                        type="button"
                        aria-label="Remove link"
                        onClick={() => {
                          void removeDocumentLink(
                            selectedDoc.id,
                            lnk.record_type,
                            lnk.record_id,
                          ).then(() =>
                            setLinks((prev) => prev.filter((item) => item.id !== lnk.id)),
                          );
                        }}
                        className="rounded p-1 text-text-secondary hover:text-negative"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}

              <form onSubmit={handleAddLink} className="mt-3 flex gap-2">
                <select
                  value={linkType}
                  onChange={(e) => setLinkType(e.target.value as BackendRecordLinkType)}
                  className="rounded-md border border-border bg-surface px-2 py-1.5 text-xs"
                >
                  <option value="transaction">Transaction</option>
                  <option value="income_source">Income source</option>
                  <option value="commitment">Commitment</option>
                  <option value="asset">Asset</option>
                  <option value="liability">Liability</option>
                  <option value="goal">Goal</option>
                </select>
                <input
                  type="text"
                  value={linkRecordId}
                  onChange={(e) => setLinkRecordId(e.target.value)}
                  placeholder="Target record UUID"
                  className="flex-1 rounded-md border border-border bg-surface px-2.5 py-1.5 text-xs"
                />
                <Button type="submit" variant="secondary" size="sm">
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  Link
                </Button>
              </form>
            </div>
          </div>
        )}
      </Drawer>

      <FinancialDocumentUploadDrawer
        open={uploadOpen}
        onOpenChange={setUploadOpen}
        entryPoint="overview"
      />
    </div>
  );
}
