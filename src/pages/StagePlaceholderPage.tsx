import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { PageHeader } from '@/components/shared/PageHeader';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { Button } from '@/components/ui/Button';

interface StagePlaceholderPageProps {
  title: string;
  checkpoint: string;
}

export function StagePlaceholderPage({ title, checkpoint }: StagePlaceholderPageProps) {
  return (
    <div className="space-y-6">
      <PageHeader
        title={title}
        description={`Scheduled for Checkpoint ${checkpoint}. Currently demonstrating Checkpoint A (App Shell, Design System & Overview).`}
        meta={<FinancialStatusIndicator label={`Checkpoint ${checkpoint}`} tone="neutral" />}
        actions={
          <Link to="/overview">
            <Button variant="secondary" size="sm">
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Overview
            </Button>
          </Link>
        }
      />
      <div className="rounded-lg border border-dashed border-border bg-surface p-8 text-center">
        <p className="text-sm font-medium text-text-primary">
          {title} will be implemented in Checkpoint {checkpoint}
        </p>
        <p className="mt-1 text-xs text-text-secondary">
          Navigation, layout shell, and design tokens are active. Approve Checkpoint A to proceed.
        </p>
      </div>
    </div>
  );
}
