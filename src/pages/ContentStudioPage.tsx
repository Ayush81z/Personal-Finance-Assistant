import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Check, Copy, RefreshCw, Save, Trash2 } from 'lucide-react';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { buildSimulatedContentDraft } from '@/services/genAiService';
import type { ContentDraft, ContentTemplateType } from '@/types/financial';

const TEMPLATE_OPTIONS: Array<{ value: ContentTemplateType; label: string }> = [
  { value: 'tds_request_email', label: 'Email requesting missing TDS certificate (Form 16A)' },
  { value: 'ca_communication', label: 'Communication to Chartered Accountant' },
  { value: 'tax_doc_checklist', label: 'Tax document preparation checklist' },
  { value: 'action_checklist', label: 'Financial action checklist' },
  { value: 'invoice_reminder', label: 'Invoice payment reminder' },
  { value: 'planning_summary', label: 'Financial planning summary' },
  { value: 'spend_reduction_plan', label: 'Expenditure reduction plan' },
  { value: 'prep_guide', label: 'Personalised financial preparation guide' },
];

export function ContentStudioPage() {
  const { contentDrafts, getGroundedContext, saveContentDraft, deleteContentDraft } =
    useFinancialStore();
  const { pushToast } = useToast();
  const location = useLocation();
  const initialTemplate = (location.state as { templateType?: ContentTemplateType } | null)
    ?.templateType;

  const [templateType, setTemplateType] = useState<ContentTemplateType>(
    initialTemplate ?? 'tds_request_email',
  );
  const [tone, setTone] = useState<ContentDraft['tone']>('professional');
  const [detailLevel, setDetailLevel] = useState<ContentDraft['detailLevel']>('standard');
  const [instructions, setInstructions] = useState('');
  const [draftTitle, setDraftTitle] = useState('');
  const [draftBody, setDraftBody] = useState('');
  const [copied, setCopied] = useState(false);

  const generateDraft = (
    nextType = templateType,
    nextTone = tone,
    nextDetail = detailLevel,
    nextInstr = instructions,
  ) => {
    const generated = buildSimulatedContentDraft(
      nextType,
      nextTone,
      nextDetail,
      nextInstr,
      getGroundedContext(),
    );
    setDraftTitle(generated.title);
    setDraftBody(generated.body);
  };

  useEffect(() => {
    generateDraft(templateType, tone, detailLevel, instructions);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [templateType]);

  const handleCopy = async () => {
    await navigator.clipboard.writeText(`${draftTitle}\n\n${draftBody}`);
    setCopied(true);
    pushToast({ title: 'Draft copied to clipboard', tone: 'info' });
    window.setTimeout(() => setCopied(false), 1500);
  };

  const handleSave = () => {
    if (!draftBody.trim()) return;
    const saved = saveContentDraft({
      title: draftTitle.trim() || 'Untitled Financial Draft',
      templateType,
      tone,
      detailLevel,
      body: draftBody,
      updatedAt: new Date().toISOString().slice(0, 10),
      provenance: 'simulated',
    });
    pushToast({
      title: 'Draft saved locally',
      description: saved.title,
      tone: 'positive',
    });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Content Studio"
        description="Draft practical financial checklists, CA notes, and missing-document requests grounded in your Fiscally profile."
        meta={
          <>
            <FinancialStatusIndicator label="Simulated Preview" tone="warning" />
            <span aria-hidden="true">·</span>
            <span>Review and edit before use — Fiscally never sends emails automatically</span>
          </>
        }
      />

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Compact Configuration Panel */}
        <section
          aria-label="Content configuration"
          className="space-y-4 rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-4"
        >
          <div>
            <label htmlFor="cs-type" className="block text-xs font-medium text-text-primary">
              Content type
            </label>
            <select
              id="cs-type"
              value={templateType}
              onChange={(e) => setTemplateType(e.target.value as ContentTemplateType)}
              className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
            >
              {TEMPLATE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="cs-tone" className="block text-xs font-medium text-text-primary">
                Tone
              </label>
              <select
                id="cs-tone"
                value={tone}
                onChange={(e) => setTone(e.target.value as ContentDraft['tone'])}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
              >
                <option value="professional">Professional</option>
                <option value="concise">Concise</option>
                <option value="detailed">Detailed</option>
              </select>
            </div>
            <div>
              <label htmlFor="cs-detail" className="block text-xs font-medium text-text-primary">
                Detail level
              </label>
              <select
                id="cs-detail"
                value={detailLevel}
                onChange={(e) => setDetailLevel(e.target.value as ContentDraft['detailLevel'])}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
              >
                <option value="brief">Brief</option>
                <option value="standard">Standard</option>
                <option value="comprehensive">Comprehensive</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="cs-instr" className="block text-xs font-medium text-text-primary">
              Additional instructions (optional)
            </label>
            <textarea
              id="cs-instr"
              rows={3}
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              placeholder="e.g. Mention invoice #INV-2026-19 or request reply by Friday..."
              className="mt-1 w-full rounded-md border border-border bg-surface p-2.5 text-sm"
            />
          </div>

          <Button
            variant="primary"
            size="md"
            className="w-full"
            onClick={() => generateDraft()}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Regenerate draft
          </Button>

          {contentDrafts.length > 0 && (
            <div className="border-t border-border pt-4">
              <p className="mb-2 text-xs font-semibold text-text-primary">
                Saved Drafts ({contentDrafts.length})
              </p>
              <ul className="space-y-1.5 text-xs">
                {contentDrafts.map((d) => (
                  <li
                    key={d.id}
                    className="flex items-center justify-between gap-2 rounded border border-border bg-bg px-2.5 py-1.5"
                  >
                    <button
                      type="button"
                      onClick={() => {
                        setDraftTitle(d.title);
                        setDraftBody(d.body);
                        setTemplateType(d.templateType);
                      }}
                      className="min-w-0 flex-1 truncate text-left font-medium text-text-primary hover:text-accent"
                    >
                      {d.title}
                    </button>
                    <button
                      type="button"
                      aria-label={`Delete ${d.title}`}
                      onClick={() => deleteContentDraft(d.id)}
                      className="text-text-secondary hover:text-negative"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>

        {/* Right: Spacious Editable Output */}
        <section
          aria-label="Editable draft output"
          className="flex flex-col rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-8"
        >
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <input
              aria-label="Draft title"
              value={draftTitle}
              onChange={(e) => setDraftTitle(e.target.value)}
              className="min-w-0 flex-1 border-0 bg-transparent text-base font-semibold text-text-primary focus:outline-none"
            />
            <div className="flex items-center gap-2">
              <Button variant="secondary" size="sm" onClick={() => void handleCopy()}>
                {copied ? (
                  <Check className="h-3.5 w-3.5 text-positive" aria-hidden="true" />
                ) : (
                  <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                <span>{copied ? 'Copied' : 'Copy'}</span>
              </Button>
              <Button variant="primary" size="sm" onClick={handleSave}>
                <Save className="h-3.5 w-3.5" aria-hidden="true" />
                Save draft
              </Button>
            </div>
          </div>

          <label htmlFor="cs-editor" className="visually-hidden">
            Editable content body
          </label>
          <textarea
            id="cs-editor"
            rows={16}
            value={draftBody}
            onChange={(e) => setDraftBody(e.target.value)}
            className="w-full flex-1 rounded-md border border-border bg-bg/40 p-4 font-sans text-sm leading-relaxed text-text-primary focus:border-accent focus:outline-none"
          />
        </section>
      </div>
    </div>
  );
}
