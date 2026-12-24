import { renderToString } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { ToastProvider } from '@/components/shared/Toast';
import { TooltipProvider } from '@/components/shared/Tooltip';
import { AuthProvider } from '@/context/AuthContext';
import { FinancialStoreProvider } from '@/context/FinancialStoreContext';
import { AppShell } from '@/layouts/AppShell';
import { LoginPage } from '@/pages/LoginPage';
import { OverviewPage } from '@/pages/OverviewPage';
import { RegisterPage } from '@/pages/RegisterPage';
import type { User } from '@/types/financial';

const EMPTY_USER: User = {
  id: '',
  name: '',
  preferredName: '',
  email: '',
  jurisdiction: 'India',
  preferredCurrency: 'INR',
  financialYear: 'FY2026-27',
  employmentType: 'Salaried',
  primaryGoals: [],
  lastDataSyncAt: '',
  isSimulatedProfile: false,
};

describe('SSR render smoke tests', () => {
  it('renders LoginPage and RegisterPage without throwing', () => {
    const loginHtml = renderToString(
      <TooltipProvider>
        <ToastProvider>
          <AuthProvider>
            <MemoryRouter initialEntries={['/login']}>
              <LoginPage />
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </TooltipProvider>,
    );
    expect(loginHtml).toContain('Sign in to Fiscally');

    const regHtml = renderToString(
      <TooltipProvider>
        <ToastProvider>
          <AuthProvider>
            <MemoryRouter initialEntries={['/register']}>
              <RegisterPage />
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </TooltipProvider>,
    );
    expect(regHtml).toContain('Create Fiscally account');
  });

  it('renders AppShell + OverviewPage with empty user without throwing', () => {
    const html = renderToString(
      <TooltipProvider>
        <ToastProvider>
          <AuthProvider>
            <FinancialStoreProvider>
              <MemoryRouter initialEntries={['/overview']}>
                <AppShell
                  user={EMPTY_USER}
                  financialYear="FY2026-27"
                  onFinancialYearChange={() => undefined}
                  onLogout={() => undefined}
                >
                  <OverviewPage />
                </AppShell>
              </MemoryRouter>
            </FinancialStoreProvider>
          </AuthProvider>
        </ToastProvider>
      </TooltipProvider>,
    );
    expect(html).toContain('Welcome back');
  });
});
