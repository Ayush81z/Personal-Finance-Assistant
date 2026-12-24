import { Component, type ErrorInfo, type ReactNode } from 'react';
import { AlertTriangle } from 'lucide-react';
import { Button } from '@/components/ui/Button';

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  error: Error | null;
  componentStack: string | null;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null, componentStack: null };

  static getDerivedStateFromError(error: Error): Partial<ErrorBoundaryState> {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Unhandled UI error:', error, info.componentStack);
    this.setState({ componentStack: info.componentStack ?? null });
  }

  render() {
    if (this.state.error) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-bg p-6">
          <div className="w-full max-w-md rounded-lg border border-negative/25 bg-surface p-6 shadow-xs">
            <div className="flex items-center gap-2 text-negative">
              <AlertTriangle className="h-5 w-5" aria-hidden="true" />
              <h1 className="text-base font-semibold text-text-primary">
                Application rendering error
              </h1>
            </div>
            <p className="mt-2 text-xs text-text-secondary">
              {this.state.error.message || 'An unexpected error occurred while rendering this view.'}
            </p>
            {this.state.componentStack && (
              <pre className="mt-2 max-h-28 overflow-auto rounded bg-bg p-2 text-[10px] text-text-secondary">
                {this.state.componentStack.trim().split('\n').slice(0, 5).join('\n')}
              </pre>
            )}
            <div className="mt-4 flex gap-2">
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  this.setState({ error: null, componentStack: null });
                  window.location.assign('/overview');
                }}
              >
                Reload workspace
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  this.setState({ error: null, componentStack: null });
                  window.location.assign('/login');
                }}
              >
                Go to sign in
              </Button>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
