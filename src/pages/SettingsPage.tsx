import { useState } from 'react';
import { Download, RotateCcw } from 'lucide-react';
import { ConfirmDialog } from '@/components/shared/Dialog';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { PageHeader } from '@/components/shared/PageHeader';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import type {
  CurrencyCode,
  FinancialPreferences,
  FinancialYearId,
  User,
} from '@/types/financial';

export function SettingsPage() {
  const {
    user,
    preferences,
    accounts,
    transactions,
    documents,
    updateUser,
    updatePreferences,
    resetSyntheticSandbox,
  } = useFinancialStore();
  const { pushToast } = useToast();

  // Personal Profile local form state
  const [name, setName] = useState(user.name);
  const [email, setEmail] = useState(user.email);
  const [dob, setDob] = useState(user.dateOfBirth ?? '');
  const [employmentType, setEmploymentType] = useState<User['employmentType']>(user.employmentType);
  const [taxResidencyStatus, setTaxResidencyStatus] = useState(
    user.taxResidencyStatus ?? 'Resident & Ordinarily Resident (ROR)',
  );

  // Financial Preferences local form state
  const [preferredFy, setPreferredFy] = useState<FinancialYearId>(
    preferences.preferredFinancialYear,
  );
  const [displayCurrency, setDisplayCurrency] = useState<CurrencyCode>(preferences.displayCurrency);
  const [minCashRupees, setMinCashRupees] = useState(
    String(preferences.minCashReserveMinor / 100),
  );
  const [emergencyTargetRupees, setEmergencyTargetRupees] = useState(
    String(preferences.emergencyFundTargetMinor / 100),
  );
  const [planningStyle, setPlanningStyle] = useState<FinancialPreferences['planningStyle']>(
    preferences.planningStyle,
  );
  const [obligationAlerts, setObligationAlerts] = useState(preferences.obligationAlertsEnabled);
  const [aiGrounding, setAiGrounding] = useState(preferences.aiGroundingEnabled);
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false);

  const handleSaveProfile = (e: React.FormEvent) => {
    e.preventDefault();
    updateUser({
      name: name.trim() || user.name,
      preferredName: (name.trim().split(' ')[0] || user.preferredName),
      email: email.trim() || user.email,
      dateOfBirth: dob || undefined,
      employmentType,
      taxResidencyStatus,
    });
    pushToast({ title: 'Personal profile updated', tone: 'positive' });
  };

  const handleSavePreferences = (e: React.FormEvent) => {
    e.preventDefault();
    updatePreferences({
      preferredFinancialYear: preferredFy,
      displayCurrency,
      minCashReserveMinor: Math.max(0, Math.round(Number(minCashRupees || 0) * 100)),
      emergencyFundTargetMinor: Math.max(0, Math.round(Number(emergencyTargetRupees || 0) * 100)),
      planningStyle,
      obligationAlertsEnabled: obligationAlerts,
      aiGroundingEnabled: aiGrounding,
    });
    pushToast({
      title: 'Financial preferences saved',
      description: 'Applied to Forecasts, Scenario Lab, and Action Centre without altering historical records.',
      tone: 'positive',
    });
  };

  const handleExportLocalData = () => {
    const payload = {
      exportedAt: new Date().toISOString(),
      note: 'Synthetic Stage 1 Fiscally local state export',
      user,
      preferences,
      accounts,
      transactionsCount: transactions.length,
      documentsCount: documents.length,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'fiscally-local-sandbox-export.json';
    a.click();
    URL.revokeObjectURL(url);
    pushToast({ title: 'Local financial data exported (JSON)', tone: 'info' });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Manage personal profile, financial planning preferences, and local synthetic sandbox controls."
        meta={
          <>
            <FinancialStatusIndicator label="Local Frontend Preferences" tone="neutral" />
            <span aria-hidden="true">·</span>
            <span>Supabase Auth & cloud backups will connect in Stage 2</span>
          </>
        }
      />

      <div className="grid gap-6 lg:grid-cols-2">
        {/* 1. Personal Profile */}
        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
          <h2 className="text-base font-semibold text-text-primary">Personal Profile</h2>
          <p className="mt-0.5 text-xs text-text-secondary">
            Tax residency and employment context for your personal CA workspace (no sensitive IDs collected).
          </p>

          <form onSubmit={handleSaveProfile} className="mt-4 space-y-3.5">
            <div>
              <label htmlFor="set-name" className="block text-xs font-medium text-text-primary">
                Full name
              </label>
              <input
                id="set-name"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm"
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="set-email" className="block text-xs font-medium text-text-primary">
                  Email address
                </label>
                <input
                  id="set-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm"
                />
              </div>
              <div>
                <label htmlFor="set-dob" className="block text-xs font-medium text-text-primary">
                  Date of birth (optional)
                </label>
                <input
                  id="set-dob"
                  type="date"
                  value={dob}
                  onChange={(e) => setDob(e.target.value)}
                  className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="set-emp" className="block text-xs font-medium text-text-primary">
                  Employment type
                </label>
                <select
                  id="set-emp"
                  value={employmentType}
                  onChange={(e) => setEmploymentType(e.target.value as User['employmentType'])}
                  className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
                >
                  <option value="Salaried + Freelance">Salaried + Freelance</option>
                  <option value="Salaried">Salaried</option>
                  <option value="Self-Employed">Self-Employed</option>
                  <option value="Freelance">Freelance</option>
                  <option value="Business Owner">Business Owner</option>
                </select>
              </div>
              <div>
                <label htmlFor="set-country" className="block text-xs font-medium text-text-primary">
                  Country of tax residence
                </label>
                <input
                  id="set-country"
                  disabled
                  value="India"
                  className="mt-1 h-9 w-full rounded-md border border-border bg-bg px-3 text-sm text-text-secondary"
                />
              </div>
            </div>

            <div>
              <label htmlFor="set-residency" className="block text-xs font-medium text-text-primary">
                Tax residency status
              </label>
              <select
                id="set-residency"
                value={taxResidencyStatus}
                onChange={(e) => setTaxResidencyStatus(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
              >
                <option value="Resident & Ordinarily Resident (ROR)">
                  Resident & Ordinarily Resident (ROR)
                </option>
                <option value="Resident but Not Ordinarily Resident (RNOR)">
                  Resident but Not Ordinarily Resident (RNOR)
                </option>
                <option value="Non-Resident (NRI)">Non-Resident (NRI)</option>
              </select>
            </div>

            <div className="flex justify-end pt-1">
              <Button type="submit" variant="primary" size="sm">
                Save profile
              </Button>
            </div>
          </form>
        </section>

        {/* 2. Financial Preferences */}
        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
          <h2 className="text-base font-semibold text-text-primary">Financial Preferences</h2>
          <p className="mt-0.5 text-xs text-text-secondary">
            Consumed by Scenario Lab, Forecasts, and Action Centre without modifying balances.
          </p>

          <form onSubmit={handleSavePreferences} className="mt-4 space-y-3.5">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="set-fy" className="block text-xs font-medium text-text-primary">
                  Preferred financial year
                </label>
                <select
                  id="set-fy"
                  value={preferredFy}
                  onChange={(e) => setPreferredFy(e.target.value as FinancialYearId)}
                  className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
                >
                  <option value="FY2026-27">FY 2026-27</option>
                  <option value="FY2025-26">FY 2025-26</option>
                </select>
              </div>
              <div>
                <label htmlFor="set-curr" className="block text-xs font-medium text-text-primary">
                  Display currency
                </label>
                <select
                  id="set-curr"
                  value={displayCurrency}
                  onChange={(e) => setDisplayCurrency(e.target.value as CurrencyCode)}
                  className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
                >
                  <option value="INR">INR (₹)</option>
                  <option value="USD">USD ($)</option>
                  <option value="EUR">EUR (€)</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="set-mincash" className="block text-xs font-medium text-text-primary">
                  Minimum cash reserve (INR)
                </label>
                <input
                  id="set-mincash"
                  type="number"
                  min="0"
                  step="5000"
                  value={minCashRupees}
                  onChange={(e) => setMinCashRupees(e.target.value)}
                  className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm tabular-nums"
                />
              </div>
              <div>
                <label htmlFor="set-emerg" className="block text-xs font-medium text-text-primary">
                  Emergency fund target (INR)
                </label>
                <input
                  id="set-emerg"
                  type="number"
                  min="0"
                  step="5000"
                  value={emergencyTargetRupees}
                  onChange={(e) => setEmergencyTargetRupees(e.target.value)}
                  className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm tabular-nums"
                />
              </div>
            </div>

            <div>
              <label htmlFor="set-style" className="block text-xs font-medium text-text-primary">
                Financial planning preference
              </label>
              <select
                id="set-style"
                value={planningStyle}
                onChange={(e) =>
                  setPlanningStyle(e.target.value as FinancialPreferences['planningStyle'])
                }
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
              >
                <option value="conservative">Conservative (Liquidity first)</option>
                <option value="balanced">Balanced (Tax & liquidity)</option>
                <option value="growth_oriented">Growth-oriented (Higher benefit)</option>
              </select>
            </div>

            <div className="space-y-2 pt-1 text-xs">
              <label className="flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={obligationAlerts}
                  onChange={(e) => setObligationAlerts(e.target.checked)}
                  className="h-4 w-4 accent-accent"
                />
                <span>Notify on upcoming tax & recurring obligation deadlines</span>
              </label>
              <label className="flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={aiGrounding}
                  onChange={(e) => setAiGrounding(e.target.checked)}
                  className="h-4 w-4 accent-accent"
                />
                <span>Allow simulated AI Workspace to reference Digital Twin context</span>
              </label>
            </div>

            <div className="flex justify-end pt-1">
              <Button type="submit" variant="primary" size="sm">
                Save preferences
              </Button>
            </div>
          </form>
        </section>
      </div>

      {/* 3. Application & Privacy */}
      <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
        <h2 className="text-base font-semibold text-text-primary">Application & Privacy</h2>
        <p className="mt-0.5 text-xs text-text-secondary">
          Stage 1 runs entirely in browser memory with synthetic financial data. Backend authentication, encryption, and cloud storage are not yet connected.
        </p>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button variant="secondary" size="sm" onClick={handleExportLocalData}>
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Export local synthetic data (JSON)
          </Button>
          <Button variant="danger" size="sm" onClick={() => setResetConfirmOpen(true)}>
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Reset synthetic sandbox
          </Button>
        </div>
      </section>

      <ConfirmDialog
        open={resetConfirmOpen}
        onOpenChange={setResetConfirmOpen}
        title="Reset synthetic sandbox?"
        description="This restores all accounts, transactions, documents, scenarios, and actions back to the initial Stage 1 synthetic profile."
        confirmLabel="Reset sandbox"
        destructive
        onConfirm={() => {
          resetSyntheticSandbox();
          pushToast({ title: 'Synthetic sandbox restored', tone: 'info' });
        }}
      />
    </div>
  );
}
