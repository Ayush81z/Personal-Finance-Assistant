import { useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ALL_NAV_ITEMS } from '@/app/navigation';
import { ToastProvider } from '@/components/shared/Toast';
import { TooltipProvider } from '@/components/shared/Tooltip';
import { AppShell } from '@/layouts/AppShell';
import { OverviewPage } from '@/pages/OverviewPage';
import { StagePlaceholderPage } from '@/pages/StagePlaceholderPage';
import { financialService } from '@/services/financialService';
import type { FinancialYearId } from '@/types/financial';

export function App() {
  const user = financialService.getCurrentUser();
  const [financialYear, setFinancialYear] = useState<FinancialYearId>(user.financialYear);

  return (
    <TooltipProvider>
      <ToastProvider>
        <BrowserRouter>
          <AppShell
            user={user}
            financialYear={financialYear}
            onFinancialYearChange={setFinancialYear}
          >
            <Routes>
              <Route path="/" element={<Navigate to="/overview" replace />} />
              <Route path="/overview" element={<OverviewPage financialYear={financialYear} />} />
              {ALL_NAV_ITEMS.filter((item) => item.path !== '/overview').map((item) => (
                <Route
                  key={item.path}
                  path={item.path}
                  element={
                    <StagePlaceholderPage title={item.label} checkpoint={item.checkpoint} />
                  }
                />
              ))}
              <Route path="*" element={<Navigate to="/overview" replace />} />
            </Routes>
          </AppShell>
        </BrowserRouter>
      </ToastProvider>
    </TooltipProvider>
  );
}
