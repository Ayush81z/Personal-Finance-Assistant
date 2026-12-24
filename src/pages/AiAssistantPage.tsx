import { useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Check,
  Copy,
  PanelLeftClose,
  PanelLeftOpen,
  Paperclip,
  Pencil,
  Plus,
  RotateCcw,
  Send,
  Trash2,
  Upload,
} from 'lucide-react';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/shared/DropdownMenu';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { SearchField } from '@/components/shared/SearchField';
import { LoadingSkeleton } from '@/components/shared/StateFeedback';
import { useToast } from '@/components/shared/Toast';
import { Tooltip } from '@/components/shared/Tooltip';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import { buildSimulatedAssistantReply } from '@/services/genAiService';
import type { AssistantMessage } from '@/types/financial';

const SUGGESTED_QUESTIONS = [
  'How much tax do I still need to pay?',
  'How can I cover my tax reserve shortage?',
  'Explain my current net worth.',
  'Why has my expenditure increased this month?',
  'Can I afford an additional monthly commitment?',
  'Which financial obligations should I prioritise?',
];

export function AiAssistantPage() {
  const {
    conversations,
    documents,
    scenarios,
    getGroundedContext,
    createConversation,
    renameConversation,
    deleteConversation,
    appendConversationMessages,
  } = useFinancialStore();
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const initialPrompt = (location.state as { initialPrompt?: string } | null)?.initialPrompt;

  const [historyOpen, setHistoryOpen] = useState(true);
  const [historySearch, setHistorySearch] = useState('');
  const [activeConvId, setActiveConvId] = useState(conversations[0]?.id ?? '');
  const [composer, setComposer] = useState(initialPrompt ?? '');
  const [attachedLabels, setAttachedLabels] = useState<string[]>([]);
  const [isGenerating, setIsGenerating] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);

  useEffect(() => {
    if (initialPrompt) {
      setComposer(initialPrompt);
    }
  }, [initialPrompt]);

  const activeConversation = useMemo(
    () => conversations.find((c) => c.id === activeConvId) ?? conversations[0],
    [conversations, activeConvId],
  );

  const filteredConversations = useMemo(() => {
    const q = historySearch.trim().toLowerCase();
    if (!q) return conversations;
    return conversations.filter((c) => c.title.toLowerCase().includes(q));
  }, [conversations, historySearch]);

  const sendQuestion = (text: string, simulateError = false) => {
    const trimmed = text.trim();
    if (!trimmed || isGenerating) return;

    let targetId = activeConversation?.id;
    if (!targetId) {
      const created = createConversation(trimmed.slice(0, 42));
      targetId = created.id;
      setActiveConvId(created.id);
    }

    const userMsg: AssistantMessage = {
      id: `msg_u_${Date.now()}`,
      role: 'user',
      content: trimmed,
      createdAt: new Date().toISOString(),
      attachedContextLabels: attachedLabels.length > 0 ? [...attachedLabels] : undefined,
    };

    appendConversationMessages(targetId, [userMsg]);
    setComposer('');
    setIsGenerating(true);

    window.setTimeout(() => {
      if (simulateError) {
        appendConversationMessages(targetId!, [
          {
            id: `msg_err_${Date.now()}`,
            role: 'assistant',
            content: 'Simulated preview could not be generated. Please retry your request.',
            createdAt: new Date().toISOString(),
            error: true,
          },
        ]);
      } else {
        const reply = buildSimulatedAssistantReply(
          trimmed,
          getGroundedContext(),
          attachedLabels,
        );
        appendConversationMessages(targetId!, [reply]);
      }
      setAttachedLabels([]);
      setIsGenerating(false);
    }, 350);
  };

  const handleCopy = async (msg: AssistantMessage) => {
    await navigator.clipboard.writeText(msg.content);
    setCopiedId(msg.id);
    pushToast({ title: 'Response copied', tone: 'info' });
    window.setTimeout(() => setCopiedId(null), 1500);
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="AI Assistant"
        description="Context-aware personal CA assistant grounded in your Financial Digital Twin, Tax Centre, Forecasts, and Scenarios."
        meta={
          <>
            <FinancialStatusIndicator label="Simulated AI Preview" tone="warning" />
            <span aria-hidden="true">·</span>
            <span>Read-only explanation layer — cannot modify records or approve actions</span>
          </>
        }
        actions={
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              const created = createConversation();
              setActiveConvId(created.id);
            }}
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            New conversation
          </Button>
        }
      />

      <div className="grid gap-4 lg:grid-cols-12">
        {/* Collapsible Conversation History */}
        {historyOpen && (
          <aside
            aria-label="Conversation history"
            className="flex flex-col rounded-lg border border-border bg-surface p-3 shadow-xs lg:col-span-4 xl:col-span-3"
          >
            <div className="mb-2.5 flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-text-primary">Conversations</span>
              <Tooltip content="Collapse history">
                <button
                  type="button"
                  aria-label="Collapse conversation history"
                  onClick={() => setHistoryOpen(false)}
                  className="rounded p-1 text-text-secondary transition-colors duration-150 hover:bg-surface-subtle hover:text-text-primary"
                >
                  <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
                </button>
              </Tooltip>
            </div>

            <SearchField
              value={historySearch}
              onChange={setHistorySearch}
              placeholder="Search conversations..."
              ariaLabel="Search conversations"
              className="mb-3"
            />

            <ul className="space-y-1">
              {filteredConversations.map((conv) => {
                const isActive = conv.id === activeConversation?.id;
                return (
                  <li
                    key={conv.id}
                    className={`group flex items-center justify-between gap-1 rounded-md px-2.5 py-2 text-xs transition-colors duration-150 ${
                      isActive
                        ? 'bg-accent-subtle text-accent'
                        : 'text-text-primary hover:bg-surface-subtle'
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => setActiveConvId(conv.id)}
                      className="min-w-0 flex-1 truncate text-left font-medium"
                    >
                      {conv.title}
                    </button>
                    <div className="flex shrink-0 items-center gap-0.5">
                      <Tooltip content="Rename">
                        <button
                          type="button"
                          aria-label={`Rename ${conv.title}`}
                          onClick={() => {
                            const next = window.prompt('Rename conversation:', conv.title);
                            if (next?.trim()) renameConversation(conv.id, next.trim());
                          }}
                          className="rounded p-1 text-text-secondary hover:text-text-primary"
                        >
                          <Pencil className="h-3 w-3" aria-hidden="true" />
                        </button>
                      </Tooltip>
                      {conversations.length > 1 && (
                        <Tooltip content="Delete">
                          <button
                            type="button"
                            aria-label={`Delete ${conv.title}`}
                            onClick={() => deleteConversation(conv.id)}
                            className="rounded p-1 text-text-secondary hover:text-negative"
                          >
                            <Trash2 className="h-3 w-3" aria-hidden="true" />
                          </button>
                        </Tooltip>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          </aside>
        )}

        {/* Main Conversation Workspace */}
        <section
          aria-label="Conversation workspace"
          className={`flex min-h-[540px] flex-col rounded-lg border border-border bg-surface shadow-xs ${
            historyOpen ? 'lg:col-span-8 xl:col-span-9' : 'lg:col-span-12'
          }`}
        >
          {/* Context Bar */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-2.5 text-xs">
            <div className="flex items-center gap-2">
              {!historyOpen && (
                <Tooltip content="Show conversation history">
                  <button
                    type="button"
                    aria-label="Expand conversation history"
                    onClick={() => setHistoryOpen(true)}
                    className="rounded p-1 text-text-secondary hover:bg-surface-subtle hover:text-text-primary"
                  >
                    <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
                  </button>
                </Tooltip>
              )}
              <span className="font-medium text-text-primary">
                {activeConversation?.title ?? 'New Conversation'}
              </span>
            </div>
            <span className="text-[11px] text-text-secondary">
              Grounded in: Digital Twin · Tax Centre · Forecasts · Scenarios · Actions
            </span>
          </div>

          {/* Messages */}
          <div className="flex-1 space-y-5 overflow-y-auto p-5">
            {(!activeConversation || activeConversation.messages.length === 0) && (
              <div className="space-y-3">
                <p className="text-sm font-medium text-text-primary">
                  Suggested questions based on your FY 2026-27 financial state
                </p>
                <div className="grid gap-2 sm:grid-cols-2">
                  {SUGGESTED_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => sendQuestion(q)}
                      className="rounded-md border border-border bg-bg/60 px-3 py-2.5 text-left text-xs font-medium text-text-primary transition-colors duration-150 hover:border-accent hover:bg-accent-subtle/30"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {activeConversation?.messages.map((msg) => (
              <div
                key={msg.id}
                className={
                  msg.role === 'user'
                    ? 'ml-auto max-w-2xl rounded-lg border border-border bg-bg px-4 py-3 text-sm text-text-primary'
                    : 'max-w-3xl space-y-3 border-l-2 border-accent/40 pl-4 text-sm text-text-primary'
                }
              >
                {msg.attachedContextLabels && msg.attachedContextLabels.length > 0 && (
                  <p className="mb-1 text-[11px] font-medium text-accent">
                    Context attached: {msg.attachedContextLabels.join(', ')}
                  </p>
                )}

                <div className="whitespace-pre-line leading-relaxed">{msg.content}</div>

                {msg.table && (
                  <div className="overflow-x-auto rounded-md border border-border">
                    <table className="w-full border-collapse text-left text-xs">
                      <thead className="border-b border-border bg-bg text-text-secondary">
                        <tr>
                          {msg.table.headers.map((h) => (
                            <th key={h} scope="col" className="px-3 py-2 font-medium">
                              {h}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border">
                        {msg.table.rows.map((row, idx) => (
                          <tr key={idx}>
                            {row.map((cell, cIdx) => (
                              <td key={cIdx} className="px-3 py-2 tabular-nums">
                                {cell}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {msg.assumptions && msg.assumptions.length > 0 && (
                  <div className="rounded-md bg-bg px-3 py-2 text-xs text-text-secondary">
                    <p className="font-semibold text-text-primary">Assumptions & limitations</p>
                    <ul className="mt-1 list-disc space-y-0.5 pl-4">
                      {msg.assumptions.map((a) => (
                        <li key={a}>{a}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {msg.references && msg.references.length > 0 && (
                  <p className="text-[11px] text-text-secondary">
                    Sources: {msg.references.join(' · ')}
                  </p>
                )}

                {msg.role === 'assistant' && (
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    {msg.actions?.map((act) => (
                      <Button
                        key={act.label}
                        variant="secondary"
                        size="sm"
                        onClick={() => navigate(act.route, { state: act.state })}
                      >
                        <span>{act.label}</span>
                        <ArrowRight className="h-3 w-3" aria-hidden="true" />
                      </Button>
                    ))}
                    {msg.error ? (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => sendQuestion('How much tax do I still need to pay?')}
                      >
                        <RotateCcw className="h-3 w-3" aria-hidden="true" />
                        Retry
                      </Button>
                    ) : (
                      <Button variant="ghost" size="sm" onClick={() => void handleCopy(msg)}>
                        {copiedId === msg.id ? (
                          <Check className="h-3 w-3 text-positive" aria-hidden="true" />
                        ) : (
                          <Copy className="h-3 w-3" aria-hidden="true" />
                        )}
                        <span>{copiedId === msg.id ? 'Copied' : 'Copy'}</span>
                      </Button>
                    )}
                  </div>
                )}
              </div>
            ))}

            {isGenerating && (
              <div className="max-w-md space-y-2 pl-4">
                <LoadingSkeleton className="h-4 w-48" />
                <LoadingSkeleton className="h-14 w-full" />
              </div>
            )}
          </div>

          {/* Suggested Pills + Composer */}
          <div className="border-t border-border p-4">
            {activeConversation && activeConversation.messages.length > 0 && (
              <div className="mb-3 flex flex-wrap gap-1.5">
                {SUGGESTED_QUESTIONS.slice(0, 4).map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => sendQuestion(q)}
                    className="rounded-full border border-border bg-bg px-2.5 py-1 text-[11px] font-medium text-text-secondary transition-colors duration-150 hover:border-accent hover:text-accent"
                  >
                    {q}
                  </button>
                ))}
              </div>
            )}

            {attachedLabels.length > 0 && (
              <div className="mb-2 flex flex-wrap items-center gap-1.5 text-xs">
                <span className="text-text-secondary">Attached:</span>
                {attachedLabels.map((lbl) => (
                  <span
                    key={lbl}
                    className="inline-flex items-center gap-1 rounded bg-accent-subtle px-2 py-0.5 text-[11px] font-medium text-accent"
                  >
                    {lbl}
                    <button
                      type="button"
                      aria-label={`Remove ${lbl}`}
                      onClick={() => setAttachedLabels((p) => p.filter((x) => x !== lbl))}
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendQuestion(composer);
              }}
              className="flex flex-col gap-2 sm:flex-row sm:items-end"
            >
              <div className="flex-1">
                <label htmlFor="ai-composer" className="visually-hidden">
                  Ask a financial question
                </label>
                <textarea
                  id="ai-composer"
                  rows={2}
                  value={composer}
                  onChange={(e) => setComposer(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault();
                      sendQuestion(composer);
                    }
                  }}
                  placeholder="Ask about your tax liability, net worth, spending trends, or upcoming obligations..."
                  className="w-full resize-none rounded-md border border-border bg-surface p-2.5 text-sm text-text-primary placeholder:text-text-secondary/75 focus:border-accent focus:outline-none"
                />
              </div>

              <div className="flex items-center gap-2">
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button type="button" variant="secondary" size="md">
                      <Paperclip className="h-4 w-4" aria-hidden="true" />
                      <span>Context</span>
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent className="w-64">
                    <div className="px-2.5 py-1.5 text-[11px] font-semibold text-text-secondary">
                      Attach existing record
                    </div>
                    {documents.slice(0, 2).map((d) => (
                      <DropdownMenuItem
                        key={d.id}
                        onSelect={() =>
                          setAttachedLabels((p) =>
                            p.includes(d.title) ? p : [...p, d.title],
                          )
                        }
                      >
                        <span className="truncate">{d.title}</span>
                      </DropdownMenuItem>
                    ))}
                    {scenarios.slice(0, 2).map((s) => (
                      <DropdownMenuItem
                        key={s.id}
                        onSelect={() =>
                          setAttachedLabels((p) =>
                            p.includes(s.name) ? p : [...p, s.name],
                          )
                        }
                      >
                        <span className="truncate">Scenario: {s.name}</span>
                      </DropdownMenuItem>
                    ))}
                    <DropdownMenuSeparator />
                    <DropdownMenuItem onSelect={() => setUploadOpen(true)}>
                      <Upload className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                      <span>Upload new document</span>
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>

                <Button
                  type="submit"
                  variant="primary"
                  size="md"
                  disabled={!composer.trim() || isGenerating}
                >
                  <Send className="h-4 w-4" aria-hidden="true" />
                  <span>Ask</span>
                </Button>
              </div>
            </form>
          </div>
        </section>
      </div>

      <FinancialDocumentUploadDrawer
        open={uploadOpen}
        onOpenChange={setUploadOpen}
        entryPoint="overview"
        onAttached={(_id, title) =>
          setAttachedLabels((p) => (p.includes(title) ? p : [...p, title]))
        }
      />
    </div>
  );
}
