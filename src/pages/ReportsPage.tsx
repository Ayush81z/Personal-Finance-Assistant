import { useMemo, useState } from 'react';
import { Copy, Download, FileBarChart2, Plus, Printer, Trash2 } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { Drawer } from '@/components/shared/Dialog';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { formatCurrency } from '@/lib/currency';
import { buildSimulatedReport } from '@/services/genAiService';
import type { GeneratedReport, ReportSectionId, ReportType } from '@/types/financial';

const REPORT_TYPE_OPTIONS: Array<{ value: ReportType; label: string }> = [
  { value: 'monthly_summary', label: 'Monthly financial summary' },
  { value: 'quarterly_review', label: 'Quarterly financial review' },
  { value: 'annual_report', label: 'Annual financial report' },
  { value: 'tax_readiness', label: 'Tax readiness report' },
  { value: 'cash_flow_forecast', label: 'Cash-flow forecast report' },
  { value: 'assets_liabilities', label: 'Assets and liabilities statement' },
  { value: 'action_progress', label: 'Financial action progress report' },
  { value: 'custom', label: 'Custom financial report' },
];

const SECTION_OPTIONS: Array<{ id: ReportSectionId; label: string }> = [
  { id: 'executive_summary', label: 'Executive summary' },
  { id: 'income_expenditure', label: 'Income and expenditure' },
  { id: 'financial_position', label: 'Financial position' },
  { id: 'tax_obligations', label: 'Tax obligations' },
  { id: 'forecasts', label: 'Forecasted financial conditions' },
  { id: 'risks', label: 'Identified financial risks' },
  { id: 'recommended_actions', label: 'Recommended actions' },
  { id: 'action_progress', label: 'Action plan progress' },
];

export function ReportsPage() {
  const {
    financialYear,
    snapshots,
    twinPosition,
    taxEstimate,
    reports,
    getGroundedContext,
    saveReport,
    renameReport,
    deleteReport,
  } = useFinancialStore();
  const { pushToast } = useToast();

  const [configOpen, setConfigOpen] = useState(false);
  const [reportType, setReportType] = useState<ReportType>('monthly_summary');
  const [periodLabel, setPeriodLabel] = useState('FY 2026-27 YTD (Apr–Dec)');
  const [selectedSections, setSelectedSections] = useState<ReportSectionId[]>([
    'executive_summary',
    'income_expenditure',
    'financial_position',
    'tax_obligations',
    'risks',
    'recommended_actions',
  ]);
  const [activeReportId, setActiveReportId] = useState<string>(reports[0]?.id ?? '');

  const activeReport = useMemo(
    () => reports.find((r) => r.id === activeReportId) ?? reports[0] ?? null,
    [reports, activeReportId],
  );

  const chartData = useMemo(
    () =>
      snapshots.slice(-6).map((s) => ({
        label: s.periodLabel.replace(' 2026', ''),
        income: s.incomeMinor / 100,
        expenditure: s.expenditureMinor / 100,
      })),
    [snapshots],
  );

  const toggleSection = (id: ReportSectionId) => {
    setSelectedSections((prev) =>
      prev.includes(id) ? prev.filter((s) => s !== id) : [...prev, id],
    );
  };

  const handleGenerate = (e: React.FormEvent) => {
    e.preventDefault();
    const draft = buildSimulatedReport(
      reportType,
      periodLabel,
      selectedSections,
      getGroundedContext(),
    );
    const created = saveReport(draft);
    setActiveReportId(created.id);
    setConfigOpen(false);
    pushToast({
      title: 'Simulated report generated & saved',
      description: created.title,
      tone: 'positive',
    });
  };

  const handleDownloadMarkdown = (rep: GeneratedReport) => {
    const md = [
      `# ${rep.title}`,
      `Generated: ${rep.generatedAt} | Period: ${rep.periodLabel} | Provenance: Simulated Preview`,
      '',
      '## Executive Summary',
      rep.executiveSummary,
      '',
      '## Key Findings',
      ...rep.findings.map((f) => `- ${f}`),
      '',
      '## Assumptions & Limitations',
      ...rep.assumptions.map((a) => `- ${a}`),
      '',
      '## Suggested Next Steps',
      ...rep.nextSteps.map((n) => `- ${n}`),
    ].join('\n');

    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${rep.title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const reportColumns: DataTableColumn<GeneratedReport>[] = [
    {
      key: 'title',
      header: 'Report Title',
      render: (row) => (
        <div>
          <p className="font-medium text-text-primary">{row.title}</p>
          <p className="text-xs text-text-secondary">{row.periodLabel}</p>
        </div>
      ),
    },
    {
      key: 'date',
      header: 'Generated',
      render: (row) => (
        <span className="text-xs tabular-nums text-text-secondary">{row.generatedAt}</span>
      ),
    },
    {
      key: 'provenance',
      header: 'Status',
      render: () => <FinancialStatusIndicator label="Simulated Preview" tone="warning" />,
    },
    {
      key: 'actions',
      header: 'Manage',
      align: 'right',
      render: (row) => (
        <div className="inline-flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              const next = window.prompt('Rename report:', row.title);
              if (next?.trim()) renameReport(row.id, next.trim());
            }}
          >
            Rename
          </Button>
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Duplicate ${row.title}`}
            onClick={() => {
              const { id: _id, ...rest } = row;
              const dup = saveReport({ ...rest, title: `${row.title} (Copy)` });
              setActiveReportId(dup.id);
              pushToast({ title: 'Report duplicated', tone: 'info' });
            }}
          >
            <Copy className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
          {reports.length > 1 && (
            <Button
              variant="ghost"
              size="sm"
              aria-label={`Delete ${row.title}`}
              onClick={() => deleteReport(row.id)}
            >
              <Trash2 className="h-3.5 w-3.5 text-negative" aria-hidden="true" />
            </Button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="print:hidden">
        <PageHeader
          title="Financial Reports"
          description="Generate structured CA-style financial reports grounded in your validated Digital Twin and simulated engine outputs."
          meta={
            <>
              <FinancialStatusIndicator label="Simulated Commentary" tone="warning" />
              <span aria-hidden="true">·</span>
              <span>All figures pulled verbatim from central FinancialStore ({financialYear})</span>
            </>
          }
          actions={
            <>
              {activeReport && (
                <>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => handleDownloadMarkdown(activeReport)}
                  >
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    Export Markdown
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => window.print()}>
                    <Printer className="h-3.5 w-3.5" aria-hidden="true" />
                    Print
                  </Button>
                </>
              )}
              <Button variant="primary" size="md" onClick={() => setConfigOpen(true)}>
                <Plus className="h-4 w-4" aria-hidden="true" />
                Generate report
              </Button>
            </>
          }
        />
      </div>

      {/* CA-Style Report Preview */}
      {activeReport && (
        <article className="rounded-lg border border-border bg-surface p-6 shadow-xs print:border-0 print:p-0 print:shadow-none">
          <header className="border-b border-border pb-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wider text-accent">
                  Fiscally · Financial Intelligence Statement
                </p>
                <h2 className="mt-1 text-xl font-semibold text-text-primary">
                  {activeReport.title}
                </h2>
                <p className="mt-1 text-xs text-text-secondary">
                  Reporting Period: {activeReport.periodLabel} · Generated: {activeReport.generatedAt}
                </p>
              </div>
              <FinancialStatusIndicator label="Simulated AI Commentary" tone="warning" />
            </div>
          </header>

          <div className="mt-5 space-y-6 text-sm">
            {activeReport.sections.includes('executive_summary') && (
              <section>
                <h3 className="text-sm font-semibold text-text-primary">1. Executive Summary</h3>
                <p className="mt-1.5 leading-relaxed text-text-secondary">
                  {activeReport.executiveSummary}
                </p>
              </section>
            )}

            {(activeReport.sections.includes('financial_position') ||
              activeReport.sections.includes('tax_obligations')) && (
              <section>
                <h3 className="mb-2 text-sm font-semibold text-text-primary">
                  2. Key Financial Figures (Observed vs Simulated)
                </h3>
                <div className="overflow-x-auto rounded-md border border-border">
                  <table className="w-full border-collapse text-left text-xs">
                    <thead className="border-b border-border bg-bg text-text-secondary">
                      <tr>
                        <th scope="col" className="px-3 py-2 font-medium">Metric</th>
                        <th scope="col" className="px-3 py-2 text-right font-medium">Amount (INR)</th>
                        <th scope="col" className="px-3 py-2 font-medium">Provenance</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      <tr>
                        <td className="px-3 py-2">Current Net Worth</td>
                        <td className="px-3 py-2 text-right font-medium">
                          <FinancialValue amountMinor={twinPosition.netWorth} />
                        </td>
                        <td className="px-3 py-2 text-text-secondary">Calculated (Observed)</td>
                      </tr>
                      <tr>
                        <td className="px-3 py-2">Available Liquid Cash</td>
                        <td className="px-3 py-2 text-right font-medium">
                          <FinancialValue amountMinor={twinPosition.availableCash} />
                        </td>
                        <td className="px-3 py-2 text-text-secondary">Observed</td>
                      </tr>
                      <tr>
                        <td className="px-3 py-2">Estimated Annual Tax Liability</td>
                        <td className="px-3 py-2 text-right font-medium">
                          <FinancialValue amountMinor={taxEstimate.estimatedAnnualLiabilityMinor} />
                        </td>
                        <td className="px-3 py-2 text-warning">Simulated</td>
                      </tr>
                      <tr>
                        <td className="px-3 py-2">TDS Withheld YTD</td>
                        <td className="px-3 py-2 text-right font-medium">
                          <FinancialValue amountMinor={taxEstimate.taxWithheldMinor} />
                        </td>
                        <td className="px-3 py-2 text-text-secondary">Observed</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </section>
            )}

            {activeReport.sections.includes('income_expenditure') && (
              <section>
                <h3 className="mb-2 text-sm font-semibold text-text-primary">
                  3. Recent 6-Month Income vs Expenditure
                </h3>
                <div className="h-[220px] w-full rounded-md border border-border p-3">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData}>
                      <CartesianGrid stroke="#E4E7EC" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="label" tick={{ fill: '#667085', fontSize: 11 }} />
                      <YAxis
                        tick={{ fill: '#667085', fontSize: 11 }}
                        width={60}
                        tickFormatter={(v: number) =>
                          formatCurrency(Math.round(v * 100), 'INR', { compact: true })
                        }
                      />
                      <RechartsTooltip
                        formatter={(val: number, name: string) => [
                          formatCurrency(Math.round(val * 100), 'INR'),
                          name,
                        ]}
                      />
                      <Bar dataKey="income" name="Income" fill="#176B5B" radius={[3, 3, 0, 0]} />
                      <Bar
                        dataKey="expenditure"
                        name="Expenditure"
                        fill="#98A2B3"
                        radius={[3, 3, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <section className="rounded-md border border-border bg-bg/50 p-4 text-xs">
                <h3 className="font-semibold text-text-primary">Key Findings</h3>
                <ul className="mt-2 list-disc space-y-1 pl-4 text-text-secondary">
                  {activeReport.findings.map((f) => (
                    <li key={f}>{f}</li>
                  ))}
                </ul>
              </section>
              <section className="rounded-md border border-border bg-bg/50 p-4 text-xs">
                <h3 className="font-semibold text-text-primary">Suggested Next Steps</h3>
                <ul className="mt-2 list-disc space-y-1 pl-4 text-text-secondary">
                  {activeReport.nextSteps.map((n) => (
                    <li key={n}>{n}</li>
                  ))}
                </ul>
              </section>
            </div>

            <footer className="border-t border-border pt-3 text-xs text-text-secondary">
              <strong>Assumptions & Limitations:</strong> {activeReport.assumptions.join(' ')}
            </footer>
          </div>
        </article>
      )}

      {/* Report History Table */}
      <section className="space-y-3 print:hidden">
        <div className="flex items-center gap-2">
          <FileBarChart2 className="h-4 w-4 text-accent" aria-hidden="true" />
          <h2 className="text-base font-semibold text-text-primary">Saved Reports History</h2>
        </div>
        <DataTable
          caption="Saved financial reports"
          columns={reportColumns}
          rows={reports}
          getRowKey={(r) => r.id}
          onRowClick={(r) => setActiveReportId(r.id)}
        />
      </section>

      {/* Configuration Drawer */}
      <Drawer
        open={configOpen}
        onOpenChange={setConfigOpen}
        title="Configure Financial Report"
        description="Select report type, period, and sections. Figures are pulled from your central FinancialStore."
      >
        <form onSubmit={handleGenerate} className="space-y-4">
          <div>
            <label htmlFor="rep-type" className="block text-xs font-medium text-text-primary">
              Report type
            </label>
            <select
              id="rep-type"
              value={reportType}
              onChange={(e) => setReportType(e.target.value as ReportType)}
              className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
            >
              {REPORT_TYPE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="rep-period" className="block text-xs font-medium text-text-primary">
              Reporting period
            </label>
            <select
              id="rep-period"
              value={periodLabel}
              onChange={(e) => setPeriodLabel(e.target.value)}
              className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
            >
              <option value="December 2026">December 2026</option>
              <option value="Q3 FY 2026-27 (Oct–Dec)">Q3 FY 2026-27 (Oct–Dec)</option>
              <option value="FY 2026-27 YTD (Apr–Dec)">FY 2026-27 YTD (Apr–Dec)</option>
            </select>
          </div>

          <div>
            <p className="mb-2 text-xs font-medium text-text-primary">Included sections</p>
            <div className="space-y-2 rounded-md border border-border bg-bg p-3">
              {SECTION_OPTIONS.map((sec) => (
                <label key={sec.id} className="flex cursor-pointer items-center gap-2 text-xs">
                  <input
                    type="checkbox"
                    checked={selectedSections.includes(sec.id)}
                    onChange={() => toggleSection(sec.id)}
                    className="h-3.5 w-3.5 accent-accent"
                  />
                  <span>{sec.label}</span>
                </label>
              ))}
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" size="sm" onClick={() => setConfigOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm">
              Generate & preview
            </Button>
          </div>
        </form>
      </Drawer>
    </div>
  );
}
