import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Archive,
  ArrowUpDown,
  Download,
  ExternalLink,
  FileWarning,
  MoreHorizontal,
  Pencil,
  Upload,
} from 'lucide-react';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { ConfirmDialog, Drawer } from '@/components/shared/Dialog';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/shared/DropdownMenu';
import { FilterControl } from '@/components/shared/FilterControl';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { SearchField } from '@/components/shared/SearchField';
import { EmptyState } from '@/components/shared/StateFeedback';
import { useToast } from '@/components/shared/Toast';
import { Tooltip } from '@/components/shared/Tooltip';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import {
  DOCUMENT_CATEGORY_OPTIONS,
  FinancialDocumentUploadDrawer,
} from '@/features/data-collection/FinancialDocumentUploadDrawer';
import type { DocumentCategory, FinancialDocument } from '@/types/financial';

function getCategoryLabel(category: DocumentCategory): string {
  return DOCUMENT_CATEGORY_OPTIONS.find((o) => o.value === category)?.label ?? category;
}

export function DocumentsPage() {
  const { documents, importJobs, updateDocument } = useFinancialStore();
  const { pushToast } = useToast();
  const navigate = useNavigate();

  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [sortDir, setSortDir] = useState<'desc' | 'asc'>('desc');
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadDefaultCategory, setUploadDefaultCategory] = useState<DocumentCategory | undefined>(
    undefined,
  );
  const [inspectDocId, setInspectDocId] = useState<string | null>(null);
  const [archiveTarget, setArchiveTarget] = useState<FinancialDocument | null>(null);

  const missingDocuments = useMemo(
    () => documents.filter((d) => !d.archived && d.status === 'missing'),
    [documents],
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return documents
      .filter((d) => !d.archived)
      .filter((d) => {
        if (q && !d.title.toLowerCase().includes(q) && !d.sourceName.toLowerCase().includes(q)) {
          return false;
        }
        if (categoryFilter !== 'all' && d.category !== categoryFilter) return false;
        if (statusFilter !== 'all' && d.status !== statusFilter) return false;
        return true;
      })
      .sort((a, b) => {
        const cmp = a.uploadedAt.localeCompare(b.uploadedAt);
        return sortDir === 'desc' ? -cmp : cmp;
      });
  }, [documents, search, categoryFilter, statusFilter, sortDir]);

  const inspectDoc = useMemo(
    () => documents.find((d) => d.id === inspectDocId) ?? null,
    [documents, inspectDocId],
  );

  const linkedImportJob = useMemo(
    () =>
      inspectDoc?.importJobId
        ? importJobs.find((j) => j.id === inspectDoc.importJobId) ?? null
        : null,
    [inspectDoc, importJobs],
  );

  const handleDownload = (doc: FinancialDocument) => {
    if (!doc.previewDataUrl) return;
    const a = document.createElement('a');
    a.href = doc.previewDataUrl;
    a.download = doc.title;
    a.click();
  };

  const navigateToLinkedRecord = (doc: FinancialDocument) => {
    if (doc.linkedRecordType === 'income_source') navigate('/income-expenses');
    else if (doc.linkedRecordType === 'transaction') navigate('/transactions');
    else navigate('/financial-twin');
  };

  const columns: DataTableColumn<FinancialDocument>[] = [
    {
      key: 'title',
      header: 'Document Name',
      render: (row) => (
        <div>
          <p className="font-medium text-text-primary">{row.title}</p>
          <p className="text-xs text-text-secondary">
            {row.sourceName} · {row.fileSizeLabel}
          </p>
        </div>
      ),
    },
    {
      key: 'category',
      header: 'Category',
      render: (row) => <span className="text-xs text-text-primary">{getCategoryLabel(row.category)}</span>,
    },
    {
      key: 'linked',
      header: 'Associated Record',
      render: (row) => (
        <span className="text-xs text-text-secondary">
          {row.linkedRecordLabel ?? 'Central repository'}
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
      header: 'Upload Date',
      render: (row) => (
        <span className="text-xs tabular-nums text-text-secondary">{row.uploadedAt}</span>
      ),
    },
    {
      key: 'status',
      header: 'Verification Status',
      render: (row) => (
        <FinancialStatusIndicator
          label={
            row.status === 'verified'
              ? 'Verified'
              : row.status === 'needs_review'
                ? 'Needs review'
                : 'Missing'
          }
          tone={
            row.status === 'verified'
              ? 'positive'
              : row.status === 'needs_review'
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
        <div onClick={(e) => e.stopPropagation()}>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button
                type="button"
                aria-label={`Actions for ${row.title}`}
                className="inline-flex h-8 w-8 items-center justify-center rounded-md text-text-secondary transition-colors duration-150 hover:bg-surface-subtle hover:text-text-primary"
              >
                <MoreHorizontal className="h-4 w-4" aria-hidden="true" />
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent>
              <DropdownMenuItem onSelect={() => setInspectDocId(row.id)}>
                <span>View & inspect</span>
              </DropdownMenuItem>
              <DropdownMenuItem
                onSelect={() => {
                  const next = window.prompt('Rename document:', row.title);
                  if (next?.trim()) {
                    updateDocument(row.id, { title: next.trim() });
                    pushToast({ title: 'Document renamed', tone: 'info' });
                  }
                }}
              >
                <Pencil className="h-3.5 w-3.5 text-text-secondary" aria-hidden="true" />
                <span>Rename</span>
              </DropdownMenuItem>
              {row.previewDataUrl && (
                <DropdownMenuItem onSelect={() => handleDownload(row)}>
                  <Download className="h-3.5 w-3.5 text-text-secondary" aria-hidden="true" />
                  <span>Download original</span>
                </DropdownMenuItem>
              )}
              {row.linkedRecordLabel && (
                <DropdownMenuItem onSelect={() => navigateToLinkedRecord(row)}>
                  <ExternalLink className="h-3.5 w-3.5 text-text-secondary" aria-hidden="true" />
                  <span>Inspect linked record</span>
                </DropdownMenuItem>
              )}
              <DropdownMenuSeparator />
              <DropdownMenuItem
                onSelect={() => setArchiveTarget(row)}
                className="text-negative"
              >
                <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Archive document</span>
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      ),
    },
  ];

  const csvRows = useMemo(() => {
    if (!inspectDoc?.previewText) return null;
    return inspectDoc.previewText
      .split(/\r?\n/)
      .filter(Boolean)
      .slice(0, 8)
      .map((line) => line.split(',').map((c) => c.trim().replace(/^"|"$/g, '')));
  }, [inspectDoc]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Documents"
        description="Central repository for every financial document uploaded across Overview, Transactions, Income & Expenses, Tax Centre, and Digital Twin."
        actions={
          <Button
            variant="primary"
            size="md"
            onClick={() => {
              setUploadDefaultCategory(undefined);
              setUploadOpen(true);
            }}
          >
            <Upload className="h-4 w-4" aria-hidden="true" />
            Upload document
          </Button>
        }
      />

      {/* Derived Missing Document Requirements */}
      {missingDocuments.length > 0 && (
        <section
          aria-label="Missing document requirements"
          className="rounded-lg border border-warning/30 bg-warning-subtle/35 p-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-start gap-2.5">
              <FileWarning className="mt-0.5 h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
              <div className="text-xs">
                <p className="font-semibold text-text-primary">
                  Missing Document Requirement ({missingDocuments.length})
                </p>
                <p className="mt-0.5 text-text-secondary">
                  {missingDocuments[0]!.title} — derived from {missingDocuments[0]!.linkedRecordLabel ?? 'recorded income source'}.
                </p>
              </div>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setUploadDefaultCategory(missingDocuments[0]!.category);
                setUploadOpen(true);
              }}
            >
              <Upload className="h-3.5 w-3.5" aria-hidden="true" />
              Upload {getCategoryLabel(missingDocuments[0]!.category)}
            </Button>
          </div>
        </section>
      )}

      {/* Compact Search & Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface p-3.5 shadow-xs">
        <SearchField
          value={search}
          onChange={setSearch}
          placeholder="Search document name or source..."
          ariaLabel="Search documents"
          className="w-full sm:max-w-xs"
        />

        <div className="flex flex-wrap items-center gap-3">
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
            label="Status"
            value={statusFilter}
            onChange={setStatusFilter}
            options={[
              { value: 'all', label: 'All statuses' },
              { value: 'verified', label: 'Verified' },
              { value: 'needs_review', label: 'Needs review' },
              { value: 'missing', label: 'Missing' },
            ]}
          />
          <Tooltip content="Toggle upload date sort order">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setSortDir((d) => (d === 'desc' ? 'asc' : 'desc'))}
            >
              <ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />
              Date ({sortDir})
            </Button>
          </Tooltip>
        </div>
      </div>

      <DataTable
        caption="Central financial documents repository"
        columns={columns}
        rows={filtered}
        getRowKey={(d) => d.id}
        onRowClick={(d) => setInspectDocId(d.id)}
        emptyState={
          <EmptyState
            title="No matching documents"
            description="Upload a financial document or adjust your search filters."
            action={
              <Button variant="primary" size="sm" onClick={() => setUploadOpen(true)}>
                Upload document
              </Button>
            }
          />
        }
      />

      {/* Document Inspection Drawer */}
      <Drawer
        open={Boolean(inspectDoc)}
        onOpenChange={(open) => {
          if (!open) setInspectDocId(null);
        }}
        title={inspectDoc?.title ?? 'Document Inspection'}
        description="Metadata, file preview, linked records, and provenance."
      >
        {inspectDoc && (
          <div className="space-y-5 text-xs">
            <dl className="divide-y divide-border rounded-lg border border-border bg-surface px-4">
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Category</dt>
                <dd className="font-medium text-text-primary">
                  <select
                    aria-label="Update document category"
                    value={inspectDoc.category}
                    onChange={(e) => {
                      updateDocument(inspectDoc.id, {
                        category: e.target.value as DocumentCategory,
                      });
                      pushToast({ title: 'Document category updated', tone: 'info' });
                    }}
                    className="rounded border border-border bg-surface px-2 py-0.5 text-xs"
                  >
                    {DOCUMENT_CATEGORY_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                </dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Source</dt>
                <dd className="text-text-primary">{inspectDoc.sourceName}</dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Financial period</dt>
                <dd className="text-text-primary">{inspectDoc.financialPeriod ?? '—'}</dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Upload date</dt>
                <dd className="tabular-nums text-text-primary">{inspectDoc.uploadedAt}</dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-text-secondary">Associated record</dt>
                <dd className="text-text-primary">
                  {inspectDoc.linkedRecordLabel ? (
                    <button
                      type="button"
                      onClick={() => {
                        setInspectDocId(null);
                        navigateToLinkedRecord(inspectDoc);
                      }}
                      className="font-medium text-accent hover:underline"
                    >
                      {inspectDoc.linkedRecordLabel}
                    </button>
                  ) : (
                    'None linked'
                  )}
                </dd>
              </div>
              {linkedImportJob && (
                <div className="flex justify-between py-2.5">
                  <dt className="text-text-secondary">Import job</dt>
                  <dd className="text-text-primary">
                    {linkedImportJob.id} ({linkedImportJob.acceptedRecords ?? linkedImportJob.recordsParsed} accepted)
                  </dd>
                </div>
              )}
            </dl>

            {/* File Preview */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-text-primary">File Preview</h3>
                {inspectDoc.previewDataUrl && (
                  <Button variant="secondary" size="sm" onClick={() => handleDownload(inspectDoc)}>
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    Download
                  </Button>
                )}
              </div>

              {csvRows ? (
                <div className="overflow-x-auto rounded-md border border-border">
                  <table className="w-full border-collapse text-left text-[11px]">
                    <tbody>
                      {csvRows.map((row, idx) => (
                        <tr key={idx} className={idx === 0 ? 'bg-bg font-semibold' : 'border-t border-border'}>
                          {row.map((cell, cIdx) => (
                            <td key={cIdx} className="px-2.5 py-1.5">
                              {cell}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : inspectDoc.previewDataUrl && inspectDoc.mimeType?.startsWith('image/') ? (
                <img
                  src={inspectDoc.previewDataUrl}
                  alt={inspectDoc.title}
                  className="max-h-64 w-full rounded-md border border-border object-contain"
                />
              ) : inspectDoc.previewDataUrl && inspectDoc.mimeType === 'application/pdf' ? (
                <iframe
                  title={inspectDoc.title}
                  src={inspectDoc.previewDataUrl}
                  className="h-64 w-full rounded-md border border-border"
                />
              ) : (
                <div className="rounded-md border border-dashed border-border bg-bg p-4 text-text-secondary">
                  No local file blob attached for this pre-seeded synthetic record. Upload a CSV, PDF, or image to inspect live browser preview.
                </div>
              )}
            </div>

            <div>
              <label htmlFor="doc-notes" className="block font-semibold text-text-primary">
                Notes
              </label>
              <textarea
                id="doc-notes"
                rows={2}
                value={inspectDoc.notes ?? ''}
                onChange={(e) => updateDocument(inspectDoc.id, { notes: e.target.value })}
                placeholder="Add reviewer notes..."
                className="mt-1 w-full rounded-md border border-border bg-surface p-2 text-xs"
              />
            </div>
          </div>
        )}
      </Drawer>

      <ConfirmDialog
        open={Boolean(archiveTarget)}
        onOpenChange={(open) => {
          if (!open) setArchiveTarget(null);
        }}
        title="Archive document?"
        description={
          archiveTarget?.linkedRecordLabel
            ? `"${archiveTarget.title}" is linked to ${archiveTarget.linkedRecordLabel}. Archiving removes it from active documents without deleting any financial records.`
            : `Archive "${archiveTarget?.title}"? Historical financial totals will remain unchanged.`
        }
        confirmLabel="Archive"
        destructive
        onConfirm={() => {
          if (!archiveTarget) return;
          updateDocument(archiveTarget.id, { archived: true });
          pushToast({
            title: 'Document archived',
            description: 'Linked financial records were preserved.',
            tone: 'info',
          });
          setArchiveTarget(null);
        }}
      />

      <FinancialDocumentUploadDrawer
        open={uploadOpen}
        onOpenChange={setUploadOpen}
        entryPoint="overview"
        defaultCategory={uploadDefaultCategory}
      />
    </div>
  );
}
