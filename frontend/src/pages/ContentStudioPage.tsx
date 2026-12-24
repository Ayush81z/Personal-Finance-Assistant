import { useEffect } from 'react';
import { Lock } from 'lucide-react';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { formatShortDate } from '@/lib/currency';

export function ContentStudioPage() {
  const {
    persistedContent,
    intelligenceLoading,
    intelligenceError,
    loadIntelligenceData,
  } = useFinancialStore();

  useEffect(() => {
    void loadIntelligenceData();
  }, [loadIntelligenceData]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Content Studio"
        description="Persisted financial checklists and draft communications from PostgreSQL."
        meta={<span>AI Content Generation · Deferred to Stage 5</span>}
        actions={
          <Button
            variant="secondary"
            size="md"
            disabled
            title="AI content generation will be enabled in Stage 5."
          >
            <Lock className="h-3.5 w-3.5" aria-hidden="true" />
            Generate draft (Stage 5)
          </Button>
        }
      />

      {intelligenceLoading && persistedContent.length === 0 ? (
        <LoadingSkeleton className="h-32 w-full" />
      ) : intelligenceError && persistedContent.length === 0 ? (
        <ErrorState
          title="Unable to load generated content"
          description={intelligenceError}
          onRetry={() => void loadIntelligenceData()}
        />
      ) : persistedContent.length === 0 ? (
        <EmptyState
          title="No persisted content drafts"
          description="Generated financial checklists and CA communications will appear here once the Stage 5 Generative AI layer is implemented."
        />
      ) : (
        <div className="space-y-3">
          {persistedContent.map((item) => (
            <section
              key={item.id}
              className="rounded-lg border border-border bg-surface p-5 shadow-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-text-primary">{item.title}</h2>
                  <p className="text-xs text-text-secondary">
                    {item.content_type.replace(/_/g, ' ')} · Prompt {item.prompt_version} ·{' '}
                    {formatShortDate(item.created_at)}
                  </p>
                </div>
                <FinancialStatusIndicator label="Persisted" tone="neutral" />
              </div>
              {item.generated_text && (
                <pre className="mt-3 whitespace-pre-wrap rounded-md border border-border bg-bg p-3 font-sans text-xs text-text-primary">
                  {item.generated_text}
                </pre>
              )}
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
