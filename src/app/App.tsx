import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ToastProvider } from '@/components/shared/Toast';
import { TooltipProvider } from '@/components/shared/Tooltip';
import { FinancialStoreProvider, useFinancialStore } from '@/context/FinancialStoreContext';
import { AppShell } from '@/layouts/AppShell';
import { ActionCentrePage } from '@/pages/ActionCentrePage';
import { AiAssistantPage } from '@/pages/AiAssistantPage';
import { ContentStudioPage } from '@/pages/ContentStudioPage';
import { DataSourcesPage } from '@/pages/DataSourcesPage';
import { DocumentsPage } from '@/pages/DocumentsPage';
import { FinancialTwinPage } from '@/pages/FinancialTwinPage';
import { ForecastsPage } from '@/pages/ForecastsPage';
import { IncomeExpensesPage } from '@/pages/IncomeExpensesPage';
import { OverviewPage } from '@/pages/OverviewPage';
import { ReportsPage } from '@/pages/ReportsPage';
import { ScenarioLabPage } from '@/pages/ScenarioLabPage';
import { SettingsPage } from '@/pages/SettingsPage';
import { TaxCentrePage } from '@/pages/TaxCentrePage';
import { TransactionsPage } from '@/pages/TransactionsPage';

function AppRoutes() {
  const { user, financialYear, setFinancialYear } = useFinancialStore();

  return (
    <AppShell
      user={user}
      financialYear={financialYear}
      onFinancialYearChange={setFinancialYear}
    >
      <Routes>
        <Route path="/" element={<Navigate to="/overview" replace />} />
        <Route path="/overview" element={<OverviewPage />} />
        <Route path="/transactions" element={<TransactionsPage />} />
        <Route path="/income-expenses" element={<IncomeExpensesPage />} />
        <Route path="/financial-twin" element={<FinancialTwinPage />} />
        <Route path="/forecasts" element={<ForecastsPage />} />
        <Route path="/tax-centre" element={<TaxCentrePage />} />
        <Route path="/scenario-lab" element={<ScenarioLabPage />} />
        <Route path="/action-centre" element={<ActionCentrePage />} />
        <Route path="/ai-assistant" element={<AiAssistantPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/content-studio" element={<ContentStudioPage />} />
        <Route path="/documents" element={<DocumentsPage />} />
        <Route path="/data-sources" element={<DataSourcesPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/overview" replace />} />
      </Routes>
    </AppShell>
  );
}

export function App() {
  return (
    <TooltipProvider>
      <ToastProvider>
        <FinancialStoreProvider>
          <BrowserRouter>
            <AppRoutes />
          </BrowserRouter>
        </FinancialStoreProvider>
      </ToastProvider>
    </TooltipProvider>
  );
}
