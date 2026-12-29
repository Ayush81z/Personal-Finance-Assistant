import { useEffect, useMemo, useState, type FormEvent } from 'react';
import {
  AlertCircle,
  ChevronDown,
  ChevronUp,
  FileText,
  Loader2,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { formatApiErrorMessage } from '@/api/errors';
import type {
  FinancialReportResponse,
  GeneratedReportContent,
  GeneratedReportSection,
  GenerateReportRequest,
  ReportSectionKey,
  ReportType,
  SourceFigureResponse,
} from '@/api/types';
import { Dialog } from '@/components/shared/Dialog';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';
import {
  getFinancialYearDateRange,
  useFinancialStore,
} from '@/context/FinancialStoreContext';
import { formatShortDate } from '@/lib/currency';

const REPORT_TYPE_OPTIONS: Array<{ value: ReportType; label: string }> = [
  { value: 'comprehensive', label: 'Comprehensive review' },
  { value: 'cashflow', label: 'Cashflow & spending' },
  { value: 'net_worth', label: 'Net worth & goals' },
  { value: 'goals', label: 'Goal progress' },
  { value: 'tax', label: 'Tax review' },
  { value: 'custom', label: 'Custom report' },
];

const REPORT_SECTIONS: Array<{
  key: ReportSectionKey;
  label: string;
  description: string;
}> = [
  {
    key: 'overview',
    label: 'Financial overview',
    description: 'Net worth, accounts, assets, liabilities, cash and health indicators.',
  },
  {
    key: 'cashflow',
    label: 'Cashflow summary',
    description: 'Income, spending, savings and category breakdown for the period.',
  },
  {
    key: 'transactions',
    label: 'Transaction analysis',
    description: 'Aggregated transaction totals and top spending descriptions.',
  },
  {
    key: 'goals',
    label: 'Goal progress',
    description: 'Goal completion, remaining amounts and required monthly savings.',
  },
  {
    key: 'forecasts',
    label: 'ML forecasts',
    description: 'Projected expenses, income, savings, cashflow and net worth with ranges.',
  },
  {
    key: 'tax',
    label: 'Tax estimate',
    description: 'Deterministic Indian tax estimate and old vs new regime comparison.',
  },
  {
    key: 'recommendations',
    label: 'Optimisation recommendations',
    description: 'Prioritised debt, emergency fund and goal-funding suggestions.',
  },
  {
    key: 'risk_and_cluster',
    label: 'Risk & behaviour profile',
    description: 'ML risk classification and financial behaviour cluster insights.',
  },
  {
    key: 'action_plans',
    label: 'Action plans',
    description: 'Existing action plans, approval status and task progress.',
  },
];

const ALL_SECTION_KEYS = REPORT_SECTIONS.map((section) => section.key);

const REPORT_TYPE_SECTIONS: Record<ReportType, ReportSectionKey[]> = {
  comprehensive: [...ALL_SECTION_KEYS],
  cashflow: ['overview', 'cashflow', 'transactions'],
  net_worth: ['overview', 'goals', 'forecasts'],
  goals: ['overview', 'goals', 'action_plans'],
  tax: ['overview', 'tax'],
  custom: [...ALL_SECTION_KEYS],
};

const REPORT_TYPE_LABELS: Record<string, string> = {
  comprehensive: 'Comprehensive review',
  cashflow: 'Cashflow & spending',
  net_worth: 'Net worth & goals',
  goals: 'Goal progress',
  tax: 'Tax review',
  custom: 'Custom report',
};

const SECTION_LABELS: Record<string, string> = Object.fromEntries(
  REPORT_SECTIONS.map((section) => [section.key, section.label]),
);

function formatSourceValue(value: unknown, unit?: string | null): string {
  if (value === null || value === undefined) return '-';
  if (typeof value === 'number') {
    if (unit === 'INR') {
      return new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR',
        maximumFractionDigits: 2,
      }).format(value);
    }
    if (unit === '%') {
      return `${value.toLocaleString('en-IN', { maximumFractionDigits: 2 })}%`;
    }
    if (unit === 'count') {
      return value.toLocaleString('en-IN', { maximumFractionDigits: 0 });
    }
    return value.toLocaleString('en-IN', { maximumFractionDigits: 2 });
  }
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (typeof value === 'string') return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

function formatGeneratedTimestamp(value?: string): string {
  if (!value) return '';
  const normalized = /[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`;
  const parsed = new Date(normalized);
  if (Number.isNaN(parsed.getTime())) return value;
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(parsed);
}

function statusLabel(status: string): string {
  const cleaned = status.replace(/_/g, ' ').trim();
  return cleaned ? cleaned.charAt(0).toUpperCase() + cleaned.slice(1) : 'Saved';
}

function SourceFiguresPanel({ sources }: { sources: SourceFigureResponse[] }) {
  if (sources.length === 0) return null;
  return (
    <section className="rounded-md border border-border bg-surface-subtle/50 p-3.5">
      <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-text-secondary">
        <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
        Source figures used
      </p>
      <div className="mt-2.5 grid gap-2.5 sm:grid-cols-2">
        {sources.map((source, index) => (
          <div
            key={`${source.tool}-${index}`}
            className="rounded-md border border-border bg-surface p-2.5"
          >
            <p className="text-[11px] font-medium text-text-primary">{source.title}</p>
            {source.figures.length > 0 && (
              <dl className="mt-1.5 space-y-1">
                {source.figures.map((figure, figureIndex) => (
                  <div
                    key={`${figure.label}-${figureIndex}`}
                    className="flex items-baseline justify-between gap-2 text-[11px]"
                  >
                    <dt className="text-text-secondary">{figure.label}</dt>
                    <dd className="text-right font-medium tabular-nums text-text-primary">
                      {formatSourceValue(figure.value, figure.unit)}
                    </dd>
                  </div>
                ))}
              </dl>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

function cleanReadableText(value: string): string {
  return value
    .replace(/\*\*(.*?)\*\*/g, '$1')
    .replace(/__(.*?)__/g, '$1')
    .replace(/\*\*/g, '')
    .replace(/^\s{0,3}#{1,6}\s+/gm, '')
    .replace(/\s*\/\/\s*/g, ' — ')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

function parseEmbeddedReportJson(rawSummary: string): {
  summary: string;
  sections?: GeneratedReportSection[];
  focus?: string[];
} {
  let candidate = rawSummary.trim();
  if (!candidate.startsWith('{') && !candidate.startsWith('```')) {
    return { summary: cleanReadableText(candidate) };
  }
  if (candidate.startsWith('```')) {
    candidate = candidate.replace(/^```(?:json)?\s*/i, '').replace(/\s*```$/, '').trim();
  }
  const start = candidate.indexOf('{');
  const end = candidate.lastIndexOf('}');
  if (start !== -1 && end > start) {
    try {
      const parsed = JSON.parse(candidate.slice(start, end + 1)) as Record<string, unknown>;
      if (parsed && typeof parsed === 'object') {
        const extractedSummary =
          typeof parsed.executive_summary === 'string'
            ? parsed.executive_summary
            : typeof parsed.summary === 'string'
              ? parsed.summary
              : '';
        const extractedSections = Array.isArray(parsed.sections)
          ? parsed.sections.filter(
              (s): s is GeneratedReportSection =>
                Boolean(s) && typeof s === 'object' && typeof (s as GeneratedReportSection).content === 'string',
            )
          : undefined;
        const extractedFocus = Array.isArray(parsed.recommended_focus)
          ? parsed.recommended_focus.filter((item): item is string => typeof item === 'string')
          : undefined;
        if (extractedSummary) {
          return {
            summary: cleanReadableText(extractedSummary),
            sections: extractedSections,
            focus: extractedFocus,
          };
        }
      }
    } catch {
      // Fall through to partial JSON regex extraction below.
    }
  }
  const partialMatch = candidate.match(/"executive_summary"\s*:\s*"((?:\\.|[^"\\])*)"/);
  if (partialMatch && partialMatch[1]) {
    try {
      return { summary: cleanReadableText(JSON.parse(`"${partialMatch[1]}"`) as string) };
    } catch {
      return {
        summary: cleanReadableText(partialMatch[1].replace(/\\n/g, '\n').replace(/\\"/g, '"')),
      };
    }
  }
  return {
    summary:
      'Executive summary could not be formatted automatically. Review the sections and source figures below.',
  };
}

function ReportContent({ content }: { content: GeneratedReportContent | null }) {
  if (!content || typeof content !== 'object') {
    return (
      <p className="mt-4 border-t border-border pt-4 text-xs text-text-secondary">
        No generated narrative is stored for this report.
      </p>
    );
  }

  const rawSummary = typeof content.executive_summary === 'string' ? content.executive_summary : '';
  const embedded = rawSummary ? parseEmbeddedReportJson(rawSummary) : { summary: '' };
  const summary = embedded.summary;
  const rawSections: GeneratedReportSection[] = Array.isArray(content.sections)
    ? content.sections.filter(
        (section): section is GeneratedReportSection =>
          Boolean(section) &&
          typeof section === 'object' &&
          typeof section.content === 'string',
      )
    : [];
  const sections =
    embedded.sections && embedded.sections.length > 0 ? embedded.sections : rawSections;
  const rawFocus = Array.isArray(content.recommended_focus)
    ? content.recommended_focus.filter((item): item is string => typeof item === 'string')
    : [];
  const focus = embedded.focus && embedded.focus.length > 0 ? embedded.focus : rawFocus;
  const sources: SourceFigureResponse[] = Array.isArray(content.source_figures)
    ? content.source_figures.filter(
        (source): source is SourceFigureResponse =>
          Boolean(source) &&
          typeof source === 'object' &&
          typeof source.tool === 'string' &&
          Array.isArray(source.figures),
      )
    : [];
  const generatedAt =
    typeof content.generated_at === 'string'
      ? formatGeneratedTimestamp(content.generated_at)
      : '';

  const hasContent =
    Boolean(summary) || sections.length > 0 || focus.length > 0 || sources.length > 0;

  return (
    <div className="mt-4 space-y-4 border-t border-border pt-4">
      {typeof content.user_instructions === 'string' && content.user_instructions && (
        <p className="rounded-md border border-border bg-surface-subtle/50 px-3 py-2 text-xs text-text-secondary">
          <span className="font-medium text-text-primary">Requested focus:</span>{' '}
          {content.user_instructions}
        </p>
      )}

      {!hasContent ? (
        <p className="text-xs text-text-secondary">
          No generated narrative is stored for this report.
        </p>
      ) : (
        <>
          {summary && (
            <section>
              <h3 className="text-sm font-semibold text-text-primary">Executive summary</h3>
              <p className="mt-1.5 whitespace-pre-wrap text-sm leading-relaxed text-text-secondary">
                {summary}
              </p>
            </section>
          )}

          {sections.map((section) => (
            <section
              key={section.key}
              className="rounded-md border border-border bg-bg p-3.5"
            >
              <h3 className="text-sm font-semibold text-text-primary">
                {section.title || SECTION_LABELS[section.key] || section.key}
              </h3>
              <p className="mt-1.5 whitespace-pre-wrap text-sm leading-relaxed text-text-secondary">
                {cleanReadableText(section.content)}
              </p>
              {Array.isArray(section.highlights) && section.highlights.length > 0 && (
                <ul className="mt-2.5 list-disc space-y-1 pl-5 text-xs text-text-secondary">
                  {section.highlights
                    .filter((item): item is string => typeof item === 'string' && item.length > 0)
                    .map((item, index) => (
                      <li key={`${section.key}-${index}`}>{cleanReadableText(item)}</li>
                    ))}
                </ul>
              )}
            </section>
          ))}

          {focus.length > 0 && (
            <section className="rounded-md border border-accent/25 bg-accent-subtle/40 p-3.5">
              <h3 className="text-sm font-semibold text-text-primary">Recommended focus</h3>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-text-secondary">
                {focus.map((item, index) => (
                  <li key={`focus-${index}`}>{cleanReadableText(item)}</li>
                ))}
              </ul>
            </section>
          )}

          <SourceFiguresPanel sources={sources} />
        </>
      )}

      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-text-muted">
        {typeof content.ai_model === 'string' && content.ai_model && (
          <span>Model: {content.ai_model}</span>
        )}
        {typeof content.prompt_version === 'string' && content.prompt_version && (
          <span>Prompt: {content.prompt_version}</span>
        )}
        {generatedAt && <span>Generated: {generatedAt}</span>}
      </div>
      {typeof content.grounding_notice === 'string' && content.grounding_notice && (
        <p className="text-[11px] leading-relaxed text-text-muted">{content.grounding_notice}</p>
      )}
    </div>
  );
}

interface GenerateReportDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  defaultStartDate: string;
  defaultEndDate: string;
  generateReport: (payload: GenerateReportRequest) => Promise<FinancialReportResponse>;
  onGenerated: (report: FinancialReportResponse) => void;
}

function GenerateReportDialog({
  open,
  onOpenChange,
  defaultStartDate,
  defaultEndDate,
  generateReport,
  onGenerated,
}: GenerateReportDialogProps) {
  const [reportName, setReportName] = useState('');
  const [reportType, setReportType] = useState<ReportType>('comprehensive');
  const [periodStart, setPeriodStart] = useState(defaultStartDate);
  const [periodEnd, setPeriodEnd] = useState(defaultEndDate);
  const [selectedSections, setSelectedSections] = useState<ReportSectionKey[]>(ALL_SECTION_KEYS);
  const [instructions, setInstructions] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setReportName('');
    setReportType('comprehensive');
    setPeriodStart(defaultStartDate);
    setPeriodEnd(defaultEndDate);
    setSelectedSections([...ALL_SECTION_KEYS]);
    setInstructions('');
    setError(null);
  }, [open, defaultStartDate, defaultEndDate]);

  const handleReportTypeChange = (nextType: ReportType) => {
    setReportType(nextType);
    if (nextType !== 'custom') {
      setSelectedSections([...REPORT_TYPE_SECTIONS[nextType]]);
    }
  };

  const toggleSection = (key: ReportSectionKey) => {
    setSelectedSections((prev) =>
      prev.includes(key) ? prev.filter((item) => item !== key) : [...prev, key],
    );
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);

    if (!periodStart || !periodEnd) {
      setError('Choose both a start date and an end date.');
      return;
    }
    if (periodEnd < periodStart) {
      setError('The end date must be on or after the start date.');
      return;
    }
    const periodDays = Math.round(
      (new Date(`${periodEnd}T00:00:00Z`).getTime() -
        new Date(`${periodStart}T00:00:00Z`).getTime()) /
        86400000,
    );
    if (periodDays > 1096) {
      setError('Choose a report period of three years or less.');
      return;
    }
    if (selectedSections.length === 0) {
      setError('Select at least one section to include in the report.');
      return;
    }

    setSubmitting(true);
    try {
      const orderedSections = ALL_SECTION_KEYS.filter((key) => selectedSections.includes(key));
      const report = await generateReport({
        report_name: reportName.trim() || null,
        report_type: reportType,
        period_start: periodStart,
        period_end: periodEnd,
        selected_sections: orderedSections,
        user_instructions: instructions.trim() || null,
      });
      onGenerated(report);
      onOpenChange(false);
    } catch (err) {
      setError(formatApiErrorMessage(err, 'Unable to generate the report.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Generate AI financial report"
      description="Fiscally gathers your authoritative financial data through approved backend tools, then Groq writes a grounded report saved to your workspace."
      className="max-h-[90vh] max-w-2xl overflow-y-auto"
    >
      <form className="space-y-4 text-xs" onSubmit={(event) => void handleSubmit(event)}>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="report-name" className="mb-1 block font-medium text-text-secondary">
              Report name (optional)
            </label>
            <input
              id="report-name"
              value={reportName}
              maxLength={200}
              onChange={(event) => setReportName(event.target.value)}
              placeholder="e.g. Annual financial review"
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
          </div>
          <div>
            <label htmlFor="report-type" className="mb-1 block font-medium text-text-secondary">
              Report type
            </label>
            <select
              id="report-type"
              value={reportType}
              onChange={(event) => handleReportTypeChange(event.target.value as ReportType)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            >
              {REPORT_TYPE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="report-period-start" className="mb-1 block font-medium text-text-secondary">
              Period start
            </label>
            <input
              id="report-period-start"
              type="date"
              value={periodStart}
              onChange={(event) => setPeriodStart(event.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
          </div>
          <div>
            <label htmlFor="report-period-end" className="mb-1 block font-medium text-text-secondary">
              Period end
            </label>
            <input
              id="report-period-end"
              type="date"
              value={periodEnd}
              onChange={(event) => setPeriodEnd(event.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
            />
          </div>
        </div>

        <fieldset>
          <legend className="mb-1 font-medium text-text-secondary">Sections to include</legend>
          <p className="mb-2 text-[11px] text-text-muted">
            Only the selected sections are fetched from your backend financial tools.
          </p>
          <div className="grid gap-2 sm:grid-cols-2">
            {REPORT_SECTIONS.map((section) => (
              <label
                key={section.key}
                className="flex cursor-pointer items-start gap-2 rounded-md border border-border bg-surface px-3 py-2.5 transition-colors hover:bg-surface-subtle/60"
              >
                <input
                  type="checkbox"
                  checked={selectedSections.includes(section.key)}
                  onChange={() => toggleSection(section.key)}
                  className="mt-0.5 h-3.5 w-3.5 shrink-0 accent-[var(--color-accent)]"
                />
                <span>
                  <span className="block text-xs font-medium text-text-primary">
                    {section.label}
                  </span>
                  <span className="mt-0.5 block text-[11px] leading-relaxed text-text-secondary">
                    {section.description}
                  </span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <div>
          <label htmlFor="report-instructions" className="mb-1 block font-medium text-text-secondary">
            Focus or custom instructions (optional)
          </label>
          <textarea
            id="report-instructions"
            rows={3}
            value={instructions}
            maxLength={1000}
            onChange={(event) => setInstructions(event.target.value)}
            placeholder="e.g. Focus on reducing discretionary spending and improving emergency savings."
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:outline-none focus:ring-2 focus:ring-accent"
          />
          <p className="mt-1 text-[11px] text-text-muted">
            Instructions guide tone and emphasis only. All figures still come from approved backend tools.
          </p>
        </div>

        <div className="rounded-md border border-border bg-surface-subtle/50 px-3 py-2.5 text-[11px] leading-relaxed text-text-secondary">
          <span className="font-medium text-text-primary">Privacy:</span> Generation runs on the
          backend using your configured GROQ_API_KEY and only your recorded data. The key is never
          sent to the browser.
        </div>

        {error && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-md border border-negative/25 bg-negative-subtle px-3 py-2 text-xs text-negative"
          >
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        <div className="flex justify-end gap-2 pt-1">
          <Button
            variant="secondary"
            size="sm"
            disabled={submitting}
            onClick={() => onOpenChange(false)}
          >
            Cancel
          </Button>
          <Button type="submit" variant="primary" size="sm" disabled={submitting}>
            {submitting ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {submitting ? 'Generating report…' : 'Generate report'}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

export function ReportsPage() {
  const {
    persistedReports,
    intelligenceLoading,
    intelligenceError,
    loadIntelligenceData,
    generateReport,
    financialYear,
  } = useFinancialStore();

  const [dialogOpen, setDialogOpen] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const defaultPeriod = useMemo(() => {
    const range = getFinancialYearDateRange(financialYear);
    const today = new Date().toISOString().slice(0, 10);
    const endDate =
      today < range.startDate ? range.startDate : today > range.endDate ? range.endDate : today;
    return { startDate: range.startDate, endDate };
  }, [financialYear]);

  useEffect(() => {
    void loadIntelligenceData();
  }, [loadIntelligenceData]);

  const handleGenerated = (report: FinancialReportResponse) => {
    setExpandedId(report.id);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Financial Reports"
        description="Generate grounded AI reports from your recorded financial data and review saved reports."
        meta={
          <span className="inline-flex items-center gap-1.5">
            <Sparkles className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
            Grounded AI report generator
          </span>
        }
        actions={
          <Button variant="primary" size="md" onClick={() => setDialogOpen(true)}>
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Generate report
          </Button>
        }
      />

      {intelligenceLoading && persistedReports.length === 0 ? (
        <LoadingSkeleton className="h-32 w-full" />
      ) : intelligenceError && persistedReports.length === 0 ? (
        <ErrorState
          title="Unable to load reports"
          description={intelligenceError}
          onRetry={() => void loadIntelligenceData()}
        />
      ) : persistedReports.length === 0 ? (
        <EmptyState
          title="No financial reports yet"
          description="Generate an AI report from your accounts, transactions, goals, tax estimate, forecasts and recommendations. Reports are saved to your account."
          action={
            <Button variant="primary" size="sm" onClick={() => setDialogOpen(true)}>
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Generate your first report
            </Button>
          }
        />
      ) : (
        <div className="space-y-3">
          {persistedReports.map((rep) => {
            const isExpanded = expandedId === rep.id;
            const isGenerated = rep.generation_status === 'generated';
            return (
              <section
                key={rep.id}
                className="rounded-lg border border-border bg-surface p-5 shadow-xs"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-base font-semibold text-text-primary">
                        {rep.report_name}
                      </h2>
                      <FinancialStatusIndicator
                        label={statusLabel(rep.generation_status)}
                        tone={isGenerated ? 'positive' : 'neutral'}
                      />
                    </div>
                    <p className="mt-1 text-xs text-text-secondary">
                      {REPORT_TYPE_LABELS[rep.report_type] ?? rep.report_type.replace(/_/g, ' ')} ·{' '}
                      {formatShortDate(rep.period_start)} to {formatShortDate(rep.period_end)} ·
                      Saved {formatShortDate(rep.created_at)}
                    </p>
                    {rep.selected_sections.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {rep.selected_sections.map((section) => (
                          <span
                            key={section}
                            className="rounded-full border border-border bg-surface-subtle px-2 py-0.5 text-[11px] text-text-secondary"
                          >
                            {SECTION_LABELS[section] ?? section.replace(/_/g, ' ')}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <Button
                    variant="secondary"
                    size="sm"
                    aria-expanded={isExpanded}
                    onClick={() => setExpandedId(isExpanded ? null : rep.id)}
                  >
                    {isExpanded ? (
                      <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    {isExpanded ? 'Hide report' : 'View report'}
                  </Button>
                </div>
                {isExpanded && <ReportContent content={rep.generated_content} />}
              </section>
            );
          })}
        </div>
      )}

      <div className="flex items-start gap-2 rounded-md border border-border bg-surface-subtle/40 px-3 py-2.5 text-[11px] leading-relaxed text-text-secondary">
        <FileText className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
        <span>
          Reports use your authenticated account data through approved read-only backend tools.
          They are informational and do not execute transactions or replace professional advice.
        </span>
      </div>

      <GenerateReportDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        defaultStartDate={defaultPeriod.startDate}
        defaultEndDate={defaultPeriod.endDate}
        generateReport={generateReport}
        onGenerated={handleGenerated}
      />
    </div>
  );
}
