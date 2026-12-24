import { useState } from 'react';
import { AlertCircle, Bot, Lock, Plus, Send } from 'lucide-react';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';

export function AiAssistantPage() {
  const { conversations, createConversation, appendConversationMessages } = useFinancialStore();
  const [activeId, setActiveId] = useState<string | null>(conversations[0]?.id ?? null);
  const [demoModeEnabled, setDemoModeEnabled] = useState(false);
  const [prompt, setPrompt] = useState('');

  const activeConv = conversations.find((c) => c.id === activeId) ?? conversations[0] ?? null;

  const handleDemoSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!demoModeEnabled || !prompt.trim()) return;
    const conv = activeConv ?? createConversation('Demo Preview');
    if (!activeId) setActiveId(conv.id);

    const now = new Date().toISOString();
    appendConversationMessages(conv.id, [
      {
        id: `u_${Date.now()}`,
        role: 'user',
        content: prompt.trim(),
        createdAt: now,
      },
      {
        id: `a_${Date.now() + 1}`,
        role: 'assistant',
        content:
          'Demonstration Mode response: Live LLM integration is deferred to Stage 5. Your real PostgreSQL financial records are never transmitted to any external AI service in Stage 2.',
        createdAt: now,
        assumptions: ['Demonstration Mode only — no real AI inference or external API call occurred.'],
      },
    ]);
    setPrompt('');
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Assistant"
        description="Conversational financial assistant workspace. Live LLM integration is deferred to Stage 5."
        meta={<FinancialStatusIndicator label="Live AI Unavailable" tone="warning" />}
        actions={
          <Button
            variant="secondary"
            size="md"
            onClick={() => setDemoModeEnabled((v) => !v)}
          >
            {demoModeEnabled ? 'Exit Demo Mode' : 'Enable Demo Mode'}
          </Button>
        }
      />

      <div className="flex items-start gap-2.5 rounded-lg border border-warning/30 bg-warning-subtle/40 px-4 py-3 text-xs">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
        <div>
          <p className="font-semibold text-warning">Live AI functionality is not yet available</p>
          <p className="mt-0.5 text-text-secondary">
            Real financial records stored in PostgreSQL are not sent to any LLM or external service.
            You may enable isolated Demonstration Mode to preview the conversation layout without
            mixing real financial data.
          </p>
        </div>
      </div>

      {!demoModeEnabled ? (
        <EmptyState
          title="AI Assistant is offline in Stage 2"
          description="Live grounded Q&A will be enabled once the Stage 5 provider-independent LLM service is integrated."
          action={
            <Button variant="secondary" size="sm" onClick={() => setDemoModeEnabled(true)}>
              <Bot className="h-4 w-4" aria-hidden="true" />
              Preview UI in Demonstration Mode
            </Button>
          }
        />
      ) : (
        <div className="grid gap-4 lg:grid-cols-12">
          <aside className="rounded-lg border border-border bg-surface p-4 shadow-xs lg:col-span-4">
            <div className="mb-3 flex items-center justify-between">
              <span className="text-xs font-semibold text-text-primary">Demo Conversations</span>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  const created = createConversation('Demo Session');
                  setActiveId(created.id);
                }}
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                New
              </Button>
            </div>
            {conversations.length === 0 ? (
              <p className="text-xs text-text-secondary">Start a demo conversation.</p>
            ) : (
              <ul className="space-y-1 text-xs">
                {conversations.map((c) => (
                  <li key={c.id}>
                    <button
                      type="button"
                      onClick={() => setActiveId(c.id)}
                      className={`w-full rounded-md px-3 py-2 text-left ${
                        activeConv?.id === c.id
                          ? 'bg-accent-subtle font-medium text-accent'
                          : 'text-text-secondary hover:bg-surface-subtle'
                      }`}
                    >
                      {c.title}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </aside>

          <section className="flex min-h-[380px] flex-col justify-between rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-8">
            <div className="space-y-4">
              {!activeConv || activeConv.messages.length === 0 ? (
                <p className="text-xs text-text-secondary">
                  Demonstration Mode active. Send a sample prompt below to test the layout.
                </p>
              ) : (
                activeConv.messages.map((m) => (
                  <div
                    key={m.id}
                    className={`rounded-md border p-3 text-xs ${
                      m.role === 'user'
                        ? 'ml-auto max-w-[80%] border-accent/25 bg-accent-subtle text-text-primary'
                        : 'border-border bg-bg text-text-primary'
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{m.content}</p>
                  </div>
                ))
              )}
            </div>

            <form onSubmit={handleDemoSubmit} className="mt-4 flex gap-2 border-t border-border pt-4">
              <input
                type="text"
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder="Type a demo prompt (no real data sent)..."
                className="flex-1 rounded-md border border-border bg-surface px-3 py-2 text-sm focus:border-accent focus:outline-none"
              />
              <Button type="submit" variant="primary" size="md">
                <Send className="h-4 w-4" aria-hidden="true" />
                Send Demo
              </Button>
              <Button type="button" variant="secondary" size="md" disabled title="Stage 5">
                <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                Live AI
              </Button>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}
