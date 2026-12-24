import { useEffect, useState } from 'react';
import { Lock, LogOut, ShieldCheck } from 'lucide-react';
import { authApi } from '@/api/auth.api';
import { formatApiErrorMessage } from '@/api/errors';
import { PageHeader } from '@/components/shared/PageHeader';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useAuth } from '@/context/AuthContext';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import type { CurrencyCode, FinancialPreferences, FinancialYearId, User } from '@/types/financial';

export function SettingsPage() {
  const { logout, logoutAll } = useAuth();
  const { user, preferences, updateUser, updatePreferences } = useFinancialStore();
  const { pushToast } = useToast();

  const [fullName, setFullName] = useState(user.name);
  const [employmentType, setEmploymentType] = useState<User['employmentType']>(user.employmentType);
  const [taxResidence, setTaxResidence] = useState(user.taxResidencyStatus ?? 'India');

  const [preferredFy, setPreferredFy] = useState<FinancialYearId>(preferences.preferredFinancialYear);
  const [currency, setCurrency] = useState<CurrencyCode>(preferences.displayCurrency);
  const [minCashRupees, setMinCashRupees] = useState(String(preferences.minCashReserveMinor / 100));
  const [emergencyRupees, setEmergencyRupees] = useState(
    String(preferences.emergencyFundTargetMinor / 100),
  );
  const [planningStyle, setPlanningStyle] = useState<FinancialPreferences['planningStyle']>(
    preferences.planningStyle,
  );
  const [obligationAlerts, setObligationAlerts] = useState(preferences.obligationAlertsEnabled);
  const [aiGrounding, setAiGrounding] = useState(preferences.aiGroundingEnabled);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPrefs, setSavingPrefs] = useState(false);
  const [savingPassword, setSavingPassword] = useState(false);

  useEffect(() => {
    setFullName(user.name);
    setEmploymentType(user.employmentType);
    setTaxResidence(user.taxResidencyStatus ?? 'India');
  }, [user]);

  useEffect(() => {
    setPreferredFy(preferences.preferredFinancialYear);
    setCurrency(preferences.displayCurrency);
    setMinCashRupees(String(preferences.minCashReserveMinor / 100));
    setEmergencyRupees(String(preferences.emergencyFundTargetMinor / 100));
    setPlanningStyle(preferences.planningStyle);
    setObligationAlerts(preferences.obligationAlertsEnabled);
    setAiGrounding(preferences.aiGroundingEnabled);
  }, [preferences]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await updateUser({
        name: fullName.trim(),
        employmentType,
        taxResidencyStatus: taxResidence.trim(),
      });
      pushToast({
        title: 'Profile updated',
        description: 'Personal profile persisted to PostgreSQL.',
        tone: 'positive',
      });
    } catch (err) {
      pushToast({
        title: 'Update failed',
        description: formatApiErrorMessage(err),
        tone: 'negative',
      });
    } finally {
      setSavingProfile(false);
    }
  };

  const handleSavePreferences = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingPrefs(true);
    try {
      await updatePreferences({
        preferredFinancialYear: preferredFy,
        displayCurrency: currency,
        minCashReserveMinor: Math.round(Number(minCashRupees || 0) * 100),
        emergencyFundTargetMinor: Math.round(Number(emergencyRupees || 0) * 100),
        planningStyle,
        obligationAlertsEnabled: obligationAlerts,
        aiGroundingEnabled: aiGrounding,
      });
      pushToast({
        title: 'Preferences updated',
        description: 'Financial preferences persisted to PostgreSQL.',
        tone: 'positive',
      });
    } catch (err) {
      pushToast({
        title: 'Update failed',
        description: formatApiErrorMessage(err),
        tone: 'negative',
      });
    } finally {
      setSavingPrefs(false);
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPassword.length < 12) {
      pushToast({
        title: 'Password too short',
        description: 'New password must be at least 12 characters.',
        tone: 'warning',
      });
      return;
    }
    setSavingPassword(true);
    try {
      await authApi.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword('');
      setNewPassword('');
      pushToast({
        title: 'Password changed',
        description: 'All existing sessions have been revoked. Please sign in again.',
        tone: 'positive',
      });
      await logout();
    } catch (err) {
      pushToast({
        title: 'Password change failed',
        description: formatApiErrorMessage(err),
        tone: 'negative',
      });
    } finally {
      setSavingPassword(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Manage your personal profile, financial preferences, and authentication sessions."
      />

      {/* Personal Profile */}
      <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
        <h2 className="text-base font-semibold text-text-primary">Personal Profile</h2>
        <form onSubmit={handleSaveProfile} className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="set-name" className="block text-xs font-medium text-text-primary">
              Full name
            </label>
            <input
              id="set-name"
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="set-email" className="block text-xs font-medium text-text-primary">
              Email address
            </label>
            <input
              id="set-email"
              type="email"
              disabled
              value={user.email}
              className="mt-1 block w-full rounded-md border border-border bg-bg px-3 py-2 text-sm text-text-secondary"
            />
          </div>
          <div>
            <label htmlFor="set-emp" className="block text-xs font-medium text-text-primary">
              Employment type
            </label>
            <select
              id="set-emp"
              value={employmentType}
              onChange={(e) => setEmploymentType(e.target.value as User['employmentType'])}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
            >
              <option value="Salaried">Salaried</option>
              <option value="Salaried + Freelance">Salaried + Freelance</option>
              <option value="Freelance">Freelance</option>
              <option value="Self-Employed">Self-Employed</option>
              <option value="Business Owner">Business Owner</option>
            </select>
          </div>
          <div>
            <label htmlFor="set-tax-res" className="block text-xs font-medium text-text-primary">
              Tax residence
            </label>
            <input
              id="set-tax-res"
              type="text"
              value={taxResidence}
              onChange={(e) => setTaxResidence(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <Button type="submit" disabled={savingProfile}>
              {savingProfile ? 'Saving...' : 'Save profile'}
            </Button>
          </div>
        </form>
      </section>

      {/* Financial Preferences */}
      <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
        <h2 className="text-base font-semibold text-text-primary">Financial Preferences</h2>
        <form onSubmit={handleSavePreferences} className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="set-fy" className="block text-xs font-medium text-text-primary">
              Preferred financial year
            </label>
            <select
              id="set-fy"
              value={preferredFy}
              onChange={(e) => setPreferredFy(e.target.value as FinancialYearId)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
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
              value={currency}
              onChange={(e) => setCurrency(e.target.value as CurrencyCode)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
            >
              <option value="INR">INR (₹)</option>
              <option value="USD">USD ($)</option>
              <option value="EUR">EUR (€)</option>
            </select>
          </div>
          <div>
            <label htmlFor="set-min-cash" className="block text-xs font-medium text-text-primary">
              Minimum cash reserve (INR)
            </label>
            <input
              id="set-min-cash"
              type="number"
              min="0"
              value={minCashRupees}
              onChange={(e) => setMinCashRupees(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm tabular-nums"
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
              value={emergencyRupees}
              onChange={(e) => setEmergencyRupees(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm tabular-nums"
            />
          </div>
          <div>
            <label htmlFor="set-plan" className="block text-xs font-medium text-text-primary">
              Planning preference
            </label>
            <select
              id="set-plan"
              value={planningStyle}
              onChange={(e) =>
                setPlanningStyle(e.target.value as FinancialPreferences['planningStyle'])
              }
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
            >
              <option value="conservative">Conservative</option>
              <option value="balanced">Balanced</option>
              <option value="growth_oriented">Growth-oriented</option>
            </select>
          </div>
          <div className="flex flex-col justify-center gap-2 text-xs">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={obligationAlerts}
                onChange={(e) => setObligationAlerts(e.target.checked)}
              />
              <span>Obligation alerts enabled</span>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={aiGrounding}
                onChange={(e) => setAiGrounding(e.target.checked)}
              />
              <span>Allow AI financial context grounding (for future Stage 5 LLM)</span>
            </label>
          </div>
          <div className="sm:col-span-2">
            <Button type="submit" disabled={savingPrefs}>
              {savingPrefs ? 'Saving...' : 'Save preferences'}
            </Button>
          </div>
        </form>
      </section>

      {/* Security & Sessions */}
      <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-accent" aria-hidden="true" />
          <h2 className="text-base font-semibold text-text-primary">Security & Sessions</h2>
        </div>

        <form onSubmit={handleChangePassword} className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="set-cur-pw" className="block text-xs font-medium text-text-primary">
              Current password
            </label>
            <input
              id="set-cur-pw"
              type="password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="set-new-pw" className="block text-xs font-medium text-text-primary">
              New password (min 12 chars)
            </label>
            <input
              id="set-new-pw"
              type="password"
              required
              minLength={12}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
            />
          </div>
          <div className="sm:col-span-2 flex flex-wrap gap-2">
            <Button type="submit" variant="secondary" disabled={savingPassword}>
              {savingPassword ? 'Updating...' : 'Change password'}
            </Button>
            <Button type="button" variant="secondary" onClick={() => void logout()}>
              <LogOut className="h-4 w-4" aria-hidden="true" />
              Sign out
            </Button>
            <Button type="button" variant="secondary" onClick={() => void logoutAll()}>
              <LogOut className="h-4 w-4" aria-hidden="true" />
              Sign out all sessions
            </Button>
          </div>
        </form>

        <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-border pt-4">
          <Button type="button" variant="secondary" size="sm" disabled title="Not supported in Stage 2">
            <Lock className="h-3.5 w-3.5" aria-hidden="true" />
            Export financial data (Unsupported)
          </Button>
          <Button type="button" variant="secondary" size="sm" disabled title="Not supported in Stage 2">
            <Lock className="h-3.5 w-3.5" aria-hidden="true" />
            Workspace reset (Unsupported)
          </Button>
        </div>
      </section>
    </div>
  );
}
