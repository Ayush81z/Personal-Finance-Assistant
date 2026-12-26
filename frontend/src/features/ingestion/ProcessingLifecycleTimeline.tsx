import { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, Clock, Loader2, RefreshCw } from 'lucide-react';
import { formatApiErrorMessage } from '@/api/errors';
import { importsApi } from '@/api/imports.api';
import { sourcesApi } from '@/api/sources.api';
import type { ImportBatchResponse } from '@/api/types';
import { Button } from '@/components/ui/Button';

const LIFECYCLE_STEPS = [
  { key: 'uploaded', label: 'Uploaded' },
  { key: 'queued', label: 'Queued' },
  { key: 'extracting', label: 'Extracting' },
  { key: 'transforming', label: 'Transforming' },
  { key: 'validating', label: 'Validating' },
  { key: 'ready', label: 'Ready for review' },
] as const;

const TERMINAL_STATUSES = new Set([
  'awaiting_review',
  'review_required',
  'ready_for_import',
  'completed',
  'partially_completed',
  'failed',
  'reversed',
  'archived',
]);

function getStepIndex(status: string): number {
  switch (status) {
    case 'uploaded':
    case 'pending_extraction':
      return 0;
    case 'queued':
      return 1;
    case 'extracting':
      return 2;
    case 'extracted':
    case 'transforming':
      return 3;
    case 'importing':
      return 4;
    case 'awaiting_review':
    case 'review_required':
    case 'ready_for_import':
    case 'completed':
    case 'partially_completed':
    case 'reversed':
      return 5;
    default:
      return 0;
  }
}

export interface ProcessingLifecycleTimelineProps {
  importBatchId: string;
  initialStatus?: string;
  onStatusChange?: (batch: ImportBatchResponse) => void;
  onOpenReview?: (importBatchId: string) => void;
}

export function ProcessingLifecycleTimeline({
  importBatchId,
  initialStatus = 'uploaded',
  onStatusChange,
  onOpenReview,
}: ProcessingLifecycleTimelineProps) {
  const [batch, setBatch] = useState<ImportBatchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);

  const status = batch?.processing_status ?? initialStatus;
  const isTerminal = TERMINAL_STATUSES.has(status);
  const isFailed = status === 'failed' || batch?.dispatch_status === 'dispatch_failed';
  const isReviewReady =
    status === 'awaiting_review' ||
    status === 'review_required' ||
    status === 'ready_for_import' ||
    status === 'partially_completed';

  useEffect(() => {
    let cancelled = false;
    let timerId: number | undefined;
    const controller = new AbortController();
    let attempt = 0;
    const maxAttempts = 60;

    const poll = async () => {
      if (cancelled) return;
      try {
        const res = await sourcesApi.getImport(importBatchId, controller.signal);
        if (cancelled) return;
        setBatch(res);
        setError(null);
        onStatusChange?.(res);

        if (TERMINAL_STATUSES.has(res.processing_status) || attempt >= maxAttempts) {
          return;
        }
        attempt += 1;
        const delayMs = attempt < 5 ? 2000 : attempt < 15 ? 3000 : 5000;
        timerId = window.setTimeout(() => {
          void poll();
        }, delayMs);
      } catch (err) {
        if (cancelled || controller.signal.aborted) return;
        setError(formatApiErrorMessage(err, 'Unable to fetch import status.'));
        attempt += 1;
        if (attempt < maxAttempts) {
          timerId = window.setTimeout(() => {
            void poll();
          }, 5000);
        }
      }
    };

    void poll();

    return () => {
      cancelled = true;
      controller.abort();
      if (timerId !== undefined) window.clearTimeout(timerId);
    };
  }, [importBatchId, onStatusChange]);

  const handleRetry = async () => {
    setRetrying(true);
    setError(null);
    try {
      const updated = await importsApi.dispatch(importBatchId);
      setBatch(updated);
      onStatusChange?.(updated);
    } catch (err) {
      setError(formatApiErrorMessage(err, 'Unable to redispatch import batch.'));
    } finally {
      setRetrying(false);
    }
  };

  const activeStep = getStepIndex(status);

  return (
    <div className="space-y-3 rounded-lg border border-border bg-bg p-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="text-xs font-semibold text-text-primary">Processing lifecycle</p>
          <p className="text-[11px] text-text-secondary">
            Batch <span className="font-mono">{importBatchId.slice(0, 8)}</span> · Status:{' '}
            <span className="font-medium text-text-primary">{status}</span>
          </p>
        </div>
        <div className="flex items-center gap-2">
          {isFailed && (
            <Button
              type="button"
              size="sm"
              variant="secondary"
              disabled={retrying}
              onClick={() => void handleRetry()}
            >
              <RefreshCw className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
              {retrying ? 'Retrying…' : 'Retry'}
            </Button>
          )}
          {isReviewReady && onOpenReview && (
            <Button type="button" size="sm" onClick={() => onOpenReview(importBatchId)}>
              Review & Import
            </Button>
          )}
        </div>
      </div>

      <ol className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {LIFECYCLE_STEPS.map((step, idx) => {
          const done = status === 'failed' ? idx < activeStep : idx < activeStep || (isTerminal && idx === 5);
          const current = !isTerminal && idx === activeStep;
          return (
            <li
              key={step.key}
              className="flex items-center gap-2 rounded-md border border-border bg-surface px-2.5 py-1.5 text-xs"
            >
              {done ? (
                <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-positive" aria-hidden="true" />
              ) : current ? (
                <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-accent" aria-hidden="true" />
              ) : status === 'failed' && idx === activeStep ? (
                <AlertCircle className="h-3.5 w-3.5 shrink-0 text-negative" aria-hidden="true" />
              ) : (
                <Clock className="h-3.5 w-3.5 shrink-0 text-text-secondary" aria-hidden="true" />
              )}
              <span className={done || current ? 'font-medium text-text-primary' : 'text-text-secondary'}>
                {step.label}
              </span>
            </li>
          );
        })}
      </ol>

      {batch?.error_summary && (
        <p className="text-xs text-negative">{batch.error_summary}</p>
      )}
      {error && <p className="text-xs text-negative">{error}</p>}
    </div>
  );
}
