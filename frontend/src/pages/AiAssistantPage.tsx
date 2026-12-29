import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  AlertCircle,
  Bot,
  CheckCircle2,
  Loader2,
  MessageSquare,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  XCircle,
} from 'lucide-react';
import { formatApiErrorMessage } from '@/api/errors';
import { genaiApi } from '@/api/genai.api';
import type {
  AiConversationResponse,
  AiConversationSummaryResponse,
  AiMessageResponse,
  AiStatusResponse,
  PendingActionProposal,
  SourceFigureResponse,
} from '@/api/types';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';

const FALLBACK_SUGGESTIONS = [
  'How much money did I spend this month?',
  'How much can I save every month?',
  'Which debt should I repay first?',
  'Am I on track to reach my financial goal?',
];

function formatCleanAssistantText(text: string): string {
  return text
    .replace(/```[\s\S]*?```/g, (block) => block.replace(/^```\w*\n?|```$/g, '').trim())
    .replace(/\*\*(.*?)\*\*/g, '$1')
    .replace(/__(.*?)__/g, '$1')
    .replace(/\*\*/g, '')
    .replace(/^\s{0,3}#{1,6}\s+/gm, '')
    .replace(/\s*\/\/\s*/g, ' — ')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

function formatTimestamp(value: string): string {
  try {
    const normalized = /[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`;
    const parsed = new Date(normalized);
    if (Number.isNaN(parsed.getTime())) return value;
    return new Intl.DateTimeFormat('en-IN', {
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
    }).format(parsed);
  } catch {
    return value;
  }
}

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
  if (Array.isArray(value)) {
    return value
      .map((item) => (typeof item === 'string' ? item : JSON.stringify(item)))
      .join(', ');
  }
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

function humanizeKey(key: string): string {
  return key
    .replace(/_/g, ' ')
    .replace(/\bpct\b/g, '%')
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function formatProposalValue(key: string, value: unknown): string {
  if (typeof value === 'number') {
    if (/amount|contribution|income|target/i.test(key)) {
      return formatSourceValue(value, 'INR');
    }
    if (/months/i.test(key)) return `${value} months`;
    return value.toLocaleString('en-IN', { maximumFractionDigits: 2 });
  }
  return formatSourceValue(value);
}

function isTableSeparatorLine(line: string): boolean {
  const trimmed = line.trim();
  if (!trimmed.includes('|')) return false;
  const cells = trimmed
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((c) => c.trim());
  return cells.length >= 2 && cells.every((c) => /^:?-{1,}:?$/.test(c));
}

function getColumnAlignments(separatorLine: string): Array<'left' | 'center' | 'right' | null> {
  return separatorLine
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((cell) => {
      const c = cell.trim();
      if (c.startsWith(':') && c.endsWith(':')) return 'center';
      if (c.endsWith(':')) return 'right';
      if (c.startsWith(':')) return 'left';
      return null;
    });
}

function splitTableCells(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((c) => formatCleanAssistantText(c.trim()));
}

function isNumericCell(value: string): boolean {
  const cleaned = value.trim();
  if (!cleaned) return false;
  if (/^(no change|n\/a|-|–|—)$/i.test(cleaned)) return true;
  return /^[+\-–—]?\s*(?:₹|INR)?\s*[\d,]+(?:\.\d+)?\s*%?$/i.test(cleaned);
}

type ContentBlock =
  | { type: 'text'; text: string }
  | {
      type: 'table';
      headers: string[];
      rows: string[][];
      alignments: Array<'left' | 'center' | 'right' | null>;
    };

function parseAssistantBlocks(rawText: string): ContentBlock[] {
  // Unwrap fenced code blocks so tables accidentally placed inside fences still render cleanly.
  const unwrapped = rawText.replace(/```[\w-]*\r?\n([\s\S]*?)```/g, '$1');
  const lines = unwrapped.split(/\r?\n/);
  const blocks: ContentBlock[] = [];
  let textBuffer: string[] = [];

  const flushText = () => {
    const joined = formatCleanAssistantText(textBuffer.join('\n'));
    if (joined) {
      blocks.push({ type: 'text', text: joined });
    }
    textBuffer = [];
  };

  let i = 0;
  while (i < lines.length) {
    const line = lines[i] ?? '';
    const nextLine = lines[i + 1] ?? '';
    if (line.includes('|') && i + 1 < lines.length && isTableSeparatorLine(nextLine)) {
      flushText();
      const headers = splitTableCells(line);
      const alignments = getColumnAlignments(nextLine);
      const rows: string[][] = [];
      i += 2;
      while (i < lines.length) {
        const candidate = (lines[i] ?? '').trim();
        if (!candidate || !candidate.includes('|')) break;
        if (isTableSeparatorLine(candidate)) {
          i += 1;
          continue;
        }
        const cells = splitTableCells(candidate);
        if (cells.length >= 2 && cells.some((c) => c.length > 0)) {
          rows.push(cells);
        }
        i += 1;
      }
      if (headers.length >= 2 && rows.length > 0) {
        blocks.push({ type: 'table', headers, rows, alignments });
      }
      continue;
    }
    textBuffer.push(line);
    i += 1;
  }
  flushText();
  return blocks;
}

function AssistantMessageContent({ content }: { content: string }) {
  const blocks = parseAssistantBlocks(content);
  if (blocks.length === 0) {
    return null;
  }
  return (
    <div className="space-y-3 text-sm leading-relaxed text-text-primary">
      {blocks.map((block, idx) => {
        if (block.type === 'text') {
          return (
            <p key={`text-${idx}`} className="whitespace-pre-wrap break-words">
              {block.text}
            </p>
          );
        }
        const columnAlign = block.headers.map((_, cIdx) => {
          const explicit = block.alignments[cIdx];
          if (explicit) return explicit;
          const isNumeric =
            cIdx > 0 && block.rows.some((row) => isNumericCell(row[cIdx] ?? ''));
          return isNumeric ? 'right' : 'left';
        });
        return (
          <div
            key={`table-${idx}`}
            className="overflow-x-auto rounded-lg border border-border bg-surface shadow-sm"
          >
            <table className="w-full border-collapse text-xs">
              <thead>
                <tr className="border-b border-border bg-surface-subtle">
                  {block.headers.map((header, hIdx) => {
                    const align = columnAlign[hIdx] ?? 'left';
                    const alignClass =
                      align === 'right'
                        ? 'text-right whitespace-nowrap'
                        : align === 'center'
                          ? 'text-center'
                          : 'text-left';
                    return (
                      <th
                        key={`th-${hIdx}`}
                        className={`px-3.5 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-text-secondary ${alignClass}`}
                      >
                        {header}
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody className="divide-y divide-border/70">
                {block.rows.map((row, rIdx) => {
                  const firstCell = (row[0] ?? '').trim();
                  const isTotalRow = /^total\b/i.test(firstCell);
                  return (
                    <tr
                      key={`tr-${rIdx}`}
                      className={`transition-colors hover:bg-surface-subtle/60 ${
                        isTotalRow
                          ? 'bg-surface-subtle/60 font-semibold'
                          : rIdx % 2 === 1
                            ? 'bg-surface-subtle/25'
                            : ''
                      }`}
                    >
                      {block.headers.map((header, cIdx) => {
                        const cell = row[cIdx] ?? '';
                        const align = columnAlign[cIdx] ?? 'left';
                        const alignClass =
                          align === 'right'
                            ? 'text-right tabular-nums whitespace-nowrap'
                            : align === 'center'
                              ? 'text-center'
                              : 'text-left';
                        const isChangeCol = /change|diff|delta|variance/i.test(header);
                        const trimmedCell = cell.trim();
                        let toneClass =
                          cIdx === 0 || isTotalRow
                            ? 'text-text-primary'
                            : 'text-text-secondary';
                        if (isChangeCol && cIdx > 0) {
                          if (/^[\-–—]/.test(trimmedCell) && !/^[\-–—]$/.test(trimmedCell)) {
                            toneClass = 'text-positive';
                          } else if (/^\+/.test(trimmedCell)) {
                            toneClass = 'text-negative';
                          } else if (/^no change$/i.test(trimmedCell)) {
                            toneClass = 'text-text-secondary/80';
                          }
                        }
                        return (
                          <td
                            key={`td-${rIdx}-${cIdx}`}
                            className={`px-3.5 py-2.5 ${
                              isTotalRow ? 'font-semibold' : cIdx === 0 ? 'font-medium' : ''
                            } ${toneClass} ${alignClass}`}
                          >
                            {cell}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        );
      })}
    </div>
  );
}

function SourceFiguresPanel({ sources }: { sources: SourceFigureResponse[] }) {
  if (!sources.length) return null;
  return (
    <div className="mt-3 space-y-2 border-t border-border/70 pt-3">
      <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-text-secondary">
        <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
        Source figures used
      </p>
      <div className="space-y-2">
        {sources.map((source, index) => (
          <div
            key={`${source.tool}-${index}`}
            className="rounded-md border border-border bg-surface-subtle/50 p-2.5"
          >
            <p className="text-[11px] font-medium text-text-primary">{source.title}</p>
            {source.figures.length > 0 && (
              <dl className="mt-1.5 grid gap-x-4 gap-y-1 sm:grid-cols-2">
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
    </div>
  );
}

function ActionProposalPanel({
  pendingAction,
  busy,
  onResolve,
}: {
  pendingAction: PendingActionProposal;
  busy: boolean;
  onResolve: (proposalId: string, approved: boolean) => void;
}) {
  const isPending = pendingAction.status === 'pending_approval';
  const proposalEntries = Object.entries(pendingAction.proposal ?? {}).filter(
    ([, value]) => value !== null && value !== undefined && value !== '',
  );

  return (
    <div className="mt-3 rounded-md border border-accent/30 bg-accent-subtle/40 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-semibold text-text-primary">
          {pendingAction.summary || 'Proposed action plan'}
        </p>
        {!isPending && (
          <span
            className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${
              pendingAction.status === 'approved'
                ? 'border-positive/25 bg-positive-subtle text-positive'
                : 'border-border bg-surface text-text-secondary'
            }`}
          >
            {pendingAction.status === 'approved' ? (
              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
            ) : (
              <XCircle className="h-3 w-3" aria-hidden="true" />
            )}
            {pendingAction.status === 'approved' ? 'Approved' : 'Rejected'}
          </span>
        )}
      </div>

      {proposalEntries.length > 0 && (
        <dl className="mt-2 grid gap-x-4 gap-y-1 text-[11px] sm:grid-cols-2">
          {proposalEntries.slice(0, 8).map(([key, value]) => (
            <div key={key} className="flex items-baseline justify-between gap-2">
              <dt className="text-text-secondary">{humanizeKey(key)}</dt>
              <dd className="text-right font-medium text-text-primary">
                {formatProposalValue(key, value)}
              </dd>
            </div>
          ))}
        </dl>
      )}

      {isPending ? (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <Button
            variant="primary"
            size="sm"
            disabled={busy}
            onClick={() => onResolve(pendingAction.proposal_id, true)}
          >
            {busy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            Approve plan
          </Button>
          <Button
            variant="secondary"
            size="sm"
            disabled={busy}
            onClick={() => onResolve(pendingAction.proposal_id, false)}
          >
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
            Reject
          </Button>
          <span className="text-[11px] text-text-secondary">
            Nothing is created or changed until you approve.
          </span>
        </div>
      ) : (
        pendingAction.plan_id && (
          <p className="mt-2 text-[11px] text-text-secondary">
            Action plan created:{' '}
            <span className="font-mono text-text-primary">{pendingAction.plan_id}</span>. Review it
            in the Action Centre.
          </p>
        )
      )}
    </div>
  );
}

function ChatMessageBubble({
  message,
  resolvingProposalId,
  onResolve,
}: {
  message: AiMessageResponse;
  resolvingProposalId: string | null;
  onResolve: (conversationMessage: AiMessageResponse, proposalId: string, approved: boolean) => void;
}) {
  const isUser = message.role === 'user';
  const references = message.context_references ?? {};
  const sources: SourceFigureResponse[] = Array.isArray(references.source_figures)
    ? references.source_figures
    : [];
  const pendingAction: PendingActionProposal | undefined = references.pending_action;
  const approval = references.action_approval;

  if (isUser) {
    return (
      <div className="flex justify-end">
        <div className="max-w-[88%] rounded-lg border border-accent/25 bg-accent-subtle px-3.5 py-2.5 text-sm text-text-primary sm:max-w-[78%]">
          <p className="whitespace-pre-wrap break-words leading-relaxed">{message.content}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex gap-2.5">
      <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-surface-subtle text-accent">
        <Bot className="h-4 w-4" aria-hidden="true" />
      </div>
      <div className="min-w-0 flex-1 rounded-lg border border-border bg-bg px-3.5 py-2.5">
        <AssistantMessageContent content={message.content} />

        {pendingAction && (
          <ActionProposalPanel
            pendingAction={pendingAction}
            busy={resolvingProposalId === pendingAction.proposal_id}
            onResolve={(proposalId, approved) => onResolve(message, proposalId, approved)}
          />
        )}

        {approval && !pendingAction && (
          <p className="mt-2 inline-flex items-center gap-1 text-[11px] text-text-secondary">
            {approval.status === 'approved' ? (
              <CheckCircle2 className="h-3 w-3 text-positive" aria-hidden="true" />
            ) : (
              <XCircle className="h-3 w-3" aria-hidden="true" />
            )}
            Proposal {approval.status}
          </p>
        )}

        <SourceFiguresPanel sources={sources} />

        <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-text-secondary">
          {message.model_identifier && <span>Model: {message.model_identifier}</span>}
          <span>{formatTimestamp(message.created_at)}</span>
          {Array.isArray(references.tools_used) && references.tools_used.length > 0 && (
            <span>{references.tools_used.length} financial data source(s)</span>
          )}
        </div>
      </div>
    </div>
  );
}

export function AiAssistantPage() {
  const [status, setStatus] = useState<AiStatusResponse | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [statusError, setStatusError] = useState<string | null>(null);

  const [conversations, setConversations] = useState<AiConversationSummaryResponse[]>([]);
  const [conversationsLoading, setConversationsLoading] = useState(true);
  const [conversationsError, setConversationsError] = useState<string | null>(null);

  const [activeId, setActiveId] = useState<string | null>(null);
  const [activeConversation, setActiveConversation] = useState<AiConversationResponse | null>(null);
  const [conversationLoading, setConversationLoading] = useState(false);
  const [conversationError, setConversationError] = useState<string | null>(null);

  const [prompt, setPrompt] = useState('');
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [resolvingProposalId, setResolvingProposalId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const skipFetchIdRef = useRef<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const configured = status?.configured === true;
  const canChat = configured && Boolean(status?.selected_model) && !statusLoading;
  const suggestions =
    status?.suggested_questions && status.suggested_questions.length > 0
      ? status.suggested_questions
      : FALLBACK_SUGGESTIONS;

  const loadStatus = useCallback(async () => {
    setStatusLoading(true);
    setStatusError(null);
    try {
      const result = await genaiApi.getStatus();
      setStatus(result);
    } catch (error) {
      setStatusError(formatApiErrorMessage(error, 'Unable to load AI assistant status.'));
    } finally {
      setStatusLoading(false);
    }
  }, []);

  const loadConversations = useCallback(async (selectFirst: boolean) => {
    setConversationsLoading(true);
    setConversationsError(null);
    try {
      const items = await genaiApi.listConversations();
      setConversations(items);
      if (selectFirst) {
        setActiveId((current) => {
          if (current) return current;
          return items[0]?.id ?? null;
        });
      }
    } catch (error) {
      setConversationsError(formatApiErrorMessage(error, 'Unable to load conversations.'));
    } finally {
      setConversationsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStatus();
    void loadConversations(true);
  }, [loadStatus, loadConversations]);

  useEffect(() => {
    if (!activeId) {
      setActiveConversation(null);
      setConversationError(null);
      setConversationLoading(false);
      return;
    }
    if (skipFetchIdRef.current === activeId) {
      skipFetchIdRef.current = null;
      setConversationLoading(false);
      return;
    }
    const controller = new AbortController();
    setConversationLoading(true);
    setConversationError(null);
    setChatError(null);
    setActionError(null);
    genaiApi
      .getConversation(activeId, controller.signal)
      .then((conversation) => {
        setActiveConversation(conversation);
      })
      .catch((error) => {
        if (controller.signal.aborted) return;
        setConversationError(formatApiErrorMessage(error, 'Unable to load this conversation.'));
      })
      .finally(() => {
        if (!controller.signal.aborted) setConversationLoading(false);
      });
    return () => controller.abort();
  }, [activeId]);

  useEffect(() => {
    const end = messagesEndRef.current;
    if (activeConversation?.messages.length && typeof end?.scrollIntoView === 'function') {
      end.scrollIntoView({ block: 'end' });
    }
  }, [activeConversation?.messages.length, sending]);

  const handleNewChat = () => {
    if (sending) return;
    setActiveId(null);
    setActiveConversation(null);
    setPrompt('');
    setChatError(null);
    setActionError(null);
    setConversationError(null);
  };

  const handleSelectConversation = (id: string) => {
    if (sending || id === activeId) return;
    setPrompt('');
    setChatError(null);
    setActionError(null);
    setActiveId(id);
  };

  const handleDeleteConversation = async (id: string) => {
    if (sending || deletingId) return;
    if (!window.confirm('Delete this conversation and its messages?')) return;
    setDeletingId(id);
    setConversationsError(null);
    try {
      await genaiApi.deleteConversation(id);
      const remaining = conversations.filter((item) => item.id !== id);
      setConversations(remaining);
      if (activeId === id) {
        setActiveConversation(null);
        setChatError(null);
        setActionError(null);
        setActiveId(remaining[0]?.id ?? null);
      }
    } catch (error) {
      setConversationsError(formatApiErrorMessage(error, 'Unable to delete conversation.'));
    } finally {
      setDeletingId(null);
    }
  };

  const submitMessage = async (rawText: string) => {
    const content = rawText.trim();
    if (!content || sending) return;
    if (!canChat) {
      setChatError(
        statusError ||
          status?.detail ||
          'The AI assistant is not configured. Set GROQ_API_KEY on the backend to enable chat.',
      );
      return;
    }

    setSending(true);
    setChatError(null);
    setActionError(null);
    setPrompt('');

    let conversationId = activeId;
    let conversationSnapshot = activeConversation;

    try {
      if (!conversationId) {
        const created = await genaiApi.createConversation();
        conversationId = created.id;
        conversationSnapshot = created;
        skipFetchIdRef.current = created.id;
        setActiveId(created.id);
        setActiveConversation(created);
        setConversations((current) => [
          {
            id: created.id,
            title: created.title,
            created_at: created.created_at,
            updated_at: created.updated_at,
            message_count: created.messages.length,
            last_message_preview: null,
          },
          ...current,
        ]);
      }

      const response = await genaiApi.sendMessage(conversationId, content);
      setActiveConversation((current) => {
        const base =
          current && current.id === conversationId
            ? current
            : conversationSnapshot && conversationSnapshot.id === conversationId
              ? conversationSnapshot
              : {
                  id: conversationId as string,
                  title: content.replace(/\n/g, ' ').slice(0, 80),
                  created_at: new Date().toISOString(),
                  updated_at: new Date().toISOString(),
                  messages: [],
                };
        return {
          ...base,
          updated_at: response.assistant_message.created_at || base.updated_at,
          messages: [...base.messages, response.user_message, response.assistant_message],
        };
      });

      const preview = response.assistant_message.content.replace(/\n/g, ' ').slice(0, 120);
      setConversations((current) => {
        const existing = current.find((item) => item.id === conversationId);
        const wasFirstMessage = !activeConversation || activeConversation.messages.length === 0;
        const updatedTitle =
          existing && wasFirstMessage && existing.title === 'New conversation'
            ? content.replace(/\n/g, ' ').slice(0, 80)
            : existing?.title || content.replace(/\n/g, ' ').slice(0, 80);
        const nextItem: AiConversationSummaryResponse = {
          id: conversationId as string,
          title: updatedTitle,
          created_at: existing?.created_at || response.user_message.created_at,
          updated_at: response.assistant_message.created_at || new Date().toISOString(),
          message_count: (existing?.message_count ?? (conversationSnapshot?.messages.length ?? 0)) + 2,
          last_message_preview: preview,
        };
        return [nextItem, ...current.filter((item) => item.id !== conversationId)];
      });
    } catch (error) {
      setChatError(formatApiErrorMessage(error, 'Unable to get a response from the AI assistant.'));
      setPrompt(content);
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void submitMessage(prompt);
  };

  const handleSuggestion = (question: string) => {
    if (!canChat || sending) {
      setPrompt(question);
      return;
    }
    void submitMessage(question);
  };

  const handleResolveAction = async (
    message: AiMessageResponse,
    proposalId: string,
    approved: boolean,
  ) => {
    const conversationId = message.conversation_id || activeId;
    if (!conversationId || resolvingProposalId) return;
    setResolvingProposalId(proposalId);
    setActionError(null);
    try {
      await genaiApi.resolveAction(conversationId, {
        proposal_id: proposalId,
        approved,
      });
      const refreshed = await genaiApi.getConversation(conversationId);
      setActiveConversation(refreshed);
      const lastMessage = refreshed.messages[refreshed.messages.length - 1];
      if (lastMessage) {
        setConversations((current) =>
          current.map((item) =>
            item.id === conversationId
              ? {
                  ...item,
                  message_count: refreshed.messages.length,
                  updated_at: refreshed.updated_at,
                  last_message_preview: lastMessage.content.replace(/\n/g, ' ').slice(0, 120),
                }
              : item,
          ),
        );
      }
    } catch (error) {
      setActionError(formatApiErrorMessage(error, 'Unable to resolve the action proposal.'));
    } finally {
      setResolvingProposalId(null);
    }
  };

  const messages = activeConversation?.messages ?? [];
  const statusTone = statusLoading
    ? 'neutral'
    : canChat
      ? 'positive'
      : configured
        ? 'warning'
        : 'warning';

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Assistant"
        description="Ask questions about your own recorded finances. Answers are grounded in approved backend tools and deterministic calculations."
        meta={
          <>
            <FinancialStatusIndicator
              label={
                statusLoading
                  ? 'Checking AI status'
                  : canChat
                    ? status?.selected_model
                      ? `Live · ${status.selected_model}`
                      : 'Live'
                    : 'AI assistant unavailable'
              }
              tone={statusTone}
            />
            <span>Backend-only Groq key · no data shared with other users</span>
          </>
        }
        actions={
          <>
            <Button
              variant="secondary"
              size="md"
              onClick={() => {
                void loadStatus();
                void loadConversations(false);
              }}
              disabled={statusLoading}
            >
              <RefreshCw
                className={`h-4 w-4 ${statusLoading ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              Refresh
            </Button>
            <Button variant="primary" size="md" onClick={handleNewChat} disabled={sending}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              New chat
            </Button>
          </>
        }
      />

      {statusLoading && !status ? (
        <div className="space-y-3 rounded-lg border border-border bg-surface p-5">
          <LoadingSkeleton className="h-5 w-56" />
          <LoadingSkeleton className="h-4 w-full max-w-xl" />
          <LoadingSkeleton className="h-24 w-full" />
        </div>
      ) : (
        <>
          {statusError && (
            <div className="flex flex-wrap items-start justify-between gap-3 rounded-lg border border-negative/25 bg-negative-subtle/40 px-4 py-3 text-xs">
              <div className="flex items-start gap-2.5">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-negative" aria-hidden="true" />
                <div>
                  <p className="font-semibold text-text-primary">
                    Unable to load AI assistant status
                  </p>
                  <p className="mt-0.5 text-text-secondary">{statusError}</p>
                </div>
              </div>
              <Button variant="secondary" size="sm" onClick={() => void loadStatus()}>
                Try again
              </Button>
            </div>
          )}

          {!statusError && status && !configured && (
            <div className="flex items-start gap-2.5 rounded-lg border border-warning/30 bg-warning-subtle/40 px-4 py-3 text-xs">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
              <div>
                <p className="font-semibold text-text-primary">
                  AI assistant is disabled on the backend
                </p>
                <p className="mt-0.5 text-text-secondary">
                  {status.detail ||
                    'Set GROQ_API_KEY in the backend environment to enable live grounded chat. The key is never exposed to the browser.'}
                </p>
              </div>
            </div>
          )}

          {!statusError && configured && !status?.selected_model && status?.detail && (
            <div className="flex items-start gap-2.5 rounded-lg border border-warning/30 bg-warning-subtle/40 px-4 py-3 text-xs">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
              <div>
                <p className="font-semibold text-text-primary">No Groq chat model is ready</p>
                <p className="mt-0.5 text-text-secondary">{status.detail}</p>
              </div>
            </div>
          )}

          <div className="grid gap-4 lg:grid-cols-12">
            <aside className="rounded-lg border border-border bg-surface p-3 shadow-xs lg:col-span-3">
              <div className="mb-2 flex items-center justify-between px-1">
                <span className="text-xs font-semibold text-text-primary">Conversations</span>
                <span className="text-[11px] text-text-secondary">{conversations.length}</span>
              </div>

              {conversationsLoading ? (
                <div className="space-y-2 p-1">
                  <LoadingSkeleton className="h-10 w-full" />
                  <LoadingSkeleton className="h-10 w-full" />
                  <LoadingSkeleton className="h-10 w-full" />
                </div>
              ) : conversationsError ? (
                <div className="space-y-2 rounded-md border border-negative/25 bg-negative-subtle/30 p-2.5 text-[11px]">
                  <p className="text-text-secondary">{conversationsError}</p>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => void loadConversations(false)}
                  >
                    Retry
                  </Button>
                </div>
              ) : conversations.length === 0 ? (
                <p className="px-1 py-2 text-xs text-text-secondary">
                  No conversations yet. Ask a question to start one.
                </p>
              ) : (
                <ul className="max-h-[520px] space-y-1 overflow-y-auto pr-0.5">
                  {conversations.map((conversation) => {
                    const selected = conversation.id === activeId;
                    return (
                      <li key={conversation.id}>
                        <div
                          className={`group flex items-start gap-1 rounded-md border px-2 py-1.5 ${
                            selected
                              ? 'border-accent/25 bg-accent-subtle'
                              : 'border-transparent hover:bg-surface-subtle'
                          }`}
                        >
                          <button
                            type="button"
                            onClick={() => handleSelectConversation(conversation.id)}
                            disabled={sending}
                            className="min-w-0 flex-1 text-left disabled:cursor-not-allowed"
                          >
                            <span
                              className={`block truncate text-xs font-medium ${
                                selected ? 'text-accent' : 'text-text-primary'
                              }`}
                            >
                              {conversation.title}
                            </span>
                            <span className="mt-0.5 block truncate text-[11px] text-text-secondary">
                              {conversation.message_count} message
                              {conversation.message_count === 1 ? '' : 's'} ·{' '}
                              {formatTimestamp(conversation.updated_at)}
                            </span>
                          </button>
                          <button
                            type="button"
                            aria-label={`Delete conversation ${conversation.title}`}
                            title="Delete conversation"
                            disabled={sending || deletingId === conversation.id}
                            onClick={(event) => {
                              event.stopPropagation();
                              void handleDeleteConversation(conversation.id);
                            }}
                            className="rounded p-1 text-text-secondary opacity-70 transition hover:bg-negative-subtle hover:text-negative disabled:cursor-not-allowed disabled:opacity-40"
                          >
                            {deletingId === conversation.id ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                            ) : (
                              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                            )}
                          </button>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </aside>

            <section className="flex min-h-[540px] flex-col overflow-hidden rounded-lg border border-border bg-surface shadow-xs lg:col-span-9">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-3">
                <div className="min-w-0">
                  <h2 className="truncate text-sm font-semibold text-text-primary">
                    {activeConversation?.title || (activeId ? 'Conversation' : 'New conversation')}
                  </h2>
                  <p className="text-[11px] text-text-secondary">
                    Answers use only your authenticated financial records. Verify important figures
                    and projections before acting.
                  </p>
                </div>
                {activeConversation?.messages.length ? (
                  <span className="text-[11px] text-text-secondary">
                    {activeConversation.messages.length} stored message
                    {activeConversation.messages.length === 1 ? '' : 's'}
                  </span>
                ) : null}
              </div>

              <div
                className="flex-1 space-y-4 overflow-y-auto px-4 py-4"
                role="log"
                aria-live="polite"
                aria-label="Conversation messages"
              >
                {conversationLoading ? (
                  <div className="space-y-3">
                    <LoadingSkeleton className="ml-auto h-12 w-2/3" />
                    <LoadingSkeleton className="h-28 w-5/6" />
                  </div>
                ) : conversationError ? (
                  <ErrorState
                    title="Could not load conversation"
                    description={conversationError}
                    onRetry={() => {
                      if (activeId) {
                        const id = activeId;
                        setActiveId(null);
                        window.setTimeout(() => setActiveId(id), 0);
                      }
                    }}
                  />
                ) : messages.length === 0 ? (
                  <div className="space-y-4">
                    <EmptyState
                      title="Ask about your recorded finances"
                      description="Try a suggested question below, or type your own. The assistant calls approved read-only backend tools and shows the source figures it used."
                    />
                    <div>
                      <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-text-primary">
                        <Sparkles className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                        Suggested questions
                      </p>
                      <div className="grid gap-2 sm:grid-cols-2">
                        {suggestions.slice(0, 6).map((question) => (
                          <button
                            key={question}
                            type="button"
                            onClick={() => handleSuggestion(question)}
                            disabled={sending}
                            className="rounded-md border border-border bg-bg px-3 py-2 text-left text-xs text-text-primary transition hover:border-accent/40 hover:bg-accent-subtle/40 disabled:cursor-not-allowed disabled:opacity-60"
                          >
                            {question}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                ) : (
                  messages.map((message) => (
                    <ChatMessageBubble
                      key={message.id}
                      message={message}
                      resolvingProposalId={resolvingProposalId}
                      onResolve={(msg, proposalId, approved) => {
                        void handleResolveAction(msg, proposalId, approved);
                      }}
                    />
                  ))
                )}

                {sending && (
                  <div className="flex items-center gap-2.5 text-xs text-text-secondary">
                    <div className="flex h-7 w-7 items-center justify-center rounded-full bg-surface-subtle text-accent">
                      <Bot className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <span className="inline-flex items-center gap-2 rounded-md border border-border bg-bg px-3 py-2">
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      Reading your financial data and preparing an answer…
                    </span>
                  </div>
                )}

                {chatError && (
                  <div
                    role="alert"
                    className="flex items-start gap-2 rounded-md border border-negative/25 bg-negative-subtle/40 px-3 py-2.5 text-xs"
                  >
                    <AlertCircle
                      className="mt-0.5 h-4 w-4 shrink-0 text-negative"
                      aria-hidden="true"
                    />
                    <div>
                      <p className="font-semibold text-text-primary">
                        The assistant could not answer
                      </p>
                      <p className="mt-0.5 text-text-secondary">{chatError}</p>
                    </div>
                  </div>
                )}

                {actionError && (
                  <div
                    role="alert"
                    className="flex items-start gap-2 rounded-md border border-negative/25 bg-negative-subtle/40 px-3 py-2.5 text-xs"
                  >
                    <AlertCircle
                      className="mt-0.5 h-4 w-4 shrink-0 text-negative"
                      aria-hidden="true"
                    />
                    <p className="text-text-secondary">{actionError}</p>
                  </div>
                )}

                <div ref={messagesEndRef} />
              </div>

              <div className="border-t border-border px-4 py-3">
                {messages.length > 0 && !conversationLoading && (
                  <div className="mb-2.5 flex flex-wrap gap-1.5">
                    {suggestions.slice(0, 4).map((question) => (
                      <button
                        key={question}
                        type="button"
                        onClick={() => handleSuggestion(question)}
                        disabled={!canChat || sending}
                        className="rounded-full border border-border bg-bg px-2.5 py-1 text-[11px] text-text-secondary transition hover:border-accent/40 hover:text-text-primary disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {question}
                      </button>
                    ))}
                  </div>
                )}

                <form onSubmit={handleSubmit} className="flex items-end gap-2">
                  <label htmlFor="ai-assistant-prompt" className="sr-only">
                    Ask the AI financial assistant
                  </label>
                  <textarea
                    id="ai-assistant-prompt"
                    value={prompt}
                    onChange={(event) => setPrompt(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === 'Enter' && !event.shiftKey) {
                        event.preventDefault();
                        if (canChat && !sending && prompt.trim()) {
                          void submitMessage(prompt);
                        }
                      }
                    }}
                    rows={2}
                    maxLength={4000}
                    disabled={!canChat || sending}
                    placeholder={
                      canChat
                        ? 'Ask about spending, goals, forecasts, debt, tax estimates… (Shift+Enter for a new line)'
                        : 'AI assistant is unavailable until configured on the backend'
                    }
                    className="min-h-[44px] flex-1 resize-y rounded-md border border-border bg-bg px-3 py-2 text-sm text-text-primary placeholder:text-text-secondary focus:border-accent focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
                  />
                  <Button
                    type="submit"
                    variant="primary"
                    size="md"
                    disabled={!canChat || sending || !prompt.trim()}
                  >
                    {sending ? (
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <Send className="h-4 w-4" aria-hidden="true" />
                    )}
                    Send
                  </Button>
                </form>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-text-secondary">
                  <span className="inline-flex items-center gap-1.5">
                    <MessageSquare className="h-3 w-3" aria-hidden="true" />
                    Grounded only in your recorded data. Forecasts and tax figures are estimates.
                  </span>
                  <span>{prompt.length}/4000</span>
                </div>
              </div>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
