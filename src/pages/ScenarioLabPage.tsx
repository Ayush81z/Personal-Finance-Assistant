import { useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight, Copy, Plus, Send, Trash2 } from 'lucide-react';
import { FinancialMetricCard } from '@/components/shared/FinancialMetricCard';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import type { FinancialScenario } from '@/types/financial';

interface ScenarioLocationState {
  preset?: {
    problemTitle: string;
    discretionaryDeltaMinor: number;
    taxReserveAllocationMinor: number;
    minCashReserveMinor: number;
  };
}

interface SliderControlProps {
  id: string;
  label: string;
  valueRupees: number;
  min: number;
  max: number;
  step: number;
  onChange: (val: number) => void;
}

function SliderControl({
  id,
  label,
  valueRupees,
  min,
  max,
  step,
  onChange,
}: SliderControlProps) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-2 text-xs">
        <label htmlFor={id} className="font-medium text-text-primary">
          {label}
        </label>
        <input
          type="number"
          aria-label={`${label} numeric value`}
          value={valueRupees}
          min={min}
          max={max}
          step={step}
          onChange={(e) => onChange(Number(e.target.value) || 0)}
          className="h-7 w-28 rounded border border-border bg-surface px-2 text-right text-xs tabular-nums text-text-primary focus:border-accent focus:outline-none"
        />
      </div>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        step={step}
        value={valueRupees}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-accent"
      />
    </div>
  );
}

export function ScenarioLabPage() {
  const {
    preferences,
    scenarios,
    twinPosition,
    saveScenario,
    renameScenario,
    deleteScenario,
    proposeAction,
  } = useFinancialStore();
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const state = (location.state as ScenarioLocationState | null) ?? null;

  const [problemBanner, setProblemBanner] = useState<string | null>(
    state?.preset?.problemTitle ?? null,
  );
  const [monthlyIncomeDelta, setMonthlyIncomeDelta] = useState(0);
  const [freelanceDelta, setFreelanceDelta] = useState(10000);
  const [discretionaryDelta, setDiscretionaryDelta] = useState(-8000);
  const [savingsAlloc, setSavingsAlloc] = useState(25000);
  const [taxReserveAlloc, setTaxReserveAlloc] = useState(20000);
  const [deductionAssumption, setDeductionAssumption] = useState(150000);
  const [contributionAssumption, setContributionAssumption] = useState(37500);
  const [minCashReserve, setMinCashReserve] = useState(
    Math.round(preferences.minCashReserveMinor / 100),
  );
  const [scenarioName, setScenarioName] = useState('Custom FY26-27 Strategy');

  useEffect(() => {
    if (state?.preset) {
      setProblemBanner(state.preset.problemTitle);
      setDiscretionaryDelta(state.preset.discretionaryDeltaMinor / 100);
      setTaxReserveAlloc(state.preset.taxReserveAllocationMinor / 100);
      setMinCashReserve(state.preset.minCashReserveMinor / 100);
    }
  }, [state]);

  // Transparent simplified mock calculations
  const baselineMonthlyCashFlowMinor = 15900000; // Dec observed baseline
  const proposedMonthlyCashFlowMinor = useMemo(() => {
    const deltaMinor = (monthlyIncomeDelta + freelanceDelta - discretionaryDelta) * 100;
    return baselineMonthlyCashFlowMinor + deltaMinor;
  }, [monthlyIncomeDelta, freelanceDelta, discretionaryDelta]);

  const proposedQuarterlyLiquidityMinor = useMemo(
    () => twinPosition.availableCash + (proposedMonthlyCashFlowMinor - savingsAlloc * 100 - taxReserveAlloc * 100),
    [twinPosition.availableCash, proposedMonthlyCashFlowMinor, savingsAlloc, taxReserveAlloc],
  );

  const estimatedTaxImpactMinor = useMemo(() => {
    const incrementalDeduction = Math.max(0, deductionAssumption - 112500);
    return -Math.round(incrementalDeduction * 0.3 * 100); // Illustrative 30% marginal relief
  }, [deductionAssumption]);

  const liquidityBreached = proposedQuarterlyLiquidityMinor < minCashReserve * 100;

  const handleSaveScenario = () => {
    const created = saveScenario({
      name: scenarioName.trim() || 'Saved Scenario',
      strategyType: 'balanced',
      monthlyIncomeDeltaMinor: monthlyIncomeDelta * 100,
      freelanceIncomeDeltaMinor: freelanceDelta * 100,
      discretionaryDeltaMinor: discretionaryDelta * 100,
      savingsAllocationMinor: savingsAlloc * 100,
      taxReserveAllocationMinor: taxReserveAlloc * 100,
      deductionAssumptionMinor: deductionAssumption * 100,
      contributionAssumptionMinor: contributionAssumption * 100,
      minCashReserveMinor: minCashReserve * 100,
      projectedNetBenefitMinor:
        proposedMonthlyCashFlowMinor - baselineMonthlyCashFlowMinor + Math.abs(estimatedTaxImpactMinor),
      taxImpactMinor: estimatedTaxImpactMinor,
      liquidityImpactMinor: proposedQuarterlyLiquidityMinor - twinPosition.availableCash,
      proposedActions: [
        `Allocate ₹${taxReserveAlloc.toLocaleString('en-IN')}/mo to tax reserve`,
        `Target ₹${savingsAlloc.toLocaleString('en-IN')}/mo savings allocation`,
      ],
      assumptions: ['Illustrative simplified linear projection'],
      constraints: [`Minimum cash reserve ≥ ₹${minCashReserve.toLocaleString('en-IN')}`],
      disadvantages: liquidityBreached
        ? ['Projected cash dips below minimum reserve floor']
        : ['Requires disciplined discretionary spend cap'],
      provenance: 'simulated',
    });
    pushToast({
      title: 'Scenario saved locally',
      description: created.name,
      tone: 'positive',
    });
  };

  const handleSendToActionCentre = (strategy: FinancialScenario) => {
    const firstAction = strategy.proposedActions[0] ?? `Execute ${strategy.name}`;
    proposeAction({
      title: firstAction,
      reason: `Generated from ${strategy.name} in Scenario Lab.`,
      expectedImpactMinor: strategy.projectedNetBenefitMinor,
      effortOrCost: 'Simulated proposal · Requires user approval',
      deadline: '2027-02-15',
      status: 'pending_approval',
      sourceScenario: strategy.name,
    });
    pushToast({
      title: 'Proposal sent to Action Centre',
      description: firstAction,
      tone: 'positive',
    });
    navigate('/action-centre');
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Scenario Lab"
        description="Interactive financial simulation workspace comparing Conservative, Balanced, and Higher-Benefit strategies."
        meta={
          <>
            <FinancialStatusIndicator label="Simulated Calculations" tone="warning" />
            <span aria-hidden="true">·</span>
            <span>OR-Tools optimisation & deterministic tax validation will connect in later stages</span>
          </>
        }
        actions={
          <Button variant="primary" size="sm" onClick={handleSaveScenario}>
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Save scenario
          </Button>
        }
      />

      {problemBanner && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-accent/30 bg-accent-subtle/60 px-4 py-2.5 text-xs">
          <span>
            <strong>Active Problem Context:</strong> {problemBanner}
          </span>
          <button
            type="button"
            onClick={() => setProblemBanner(null)}
            className="font-medium text-accent hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Split Layout: Controls Left, Results Right */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section
          aria-label="Scenario controls"
          className="space-y-4 rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-5"
        >
          <div>
            <label htmlFor="scen-name" className="block text-xs font-semibold text-text-primary">
              Scenario name
            </label>
            <input
              id="scen-name"
              value={scenarioName}
              onChange={(e) => setScenarioName(e.target.value)}
              className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm"
            />
          </div>

          <SliderControl
            id="sl-inc"
            label="Monthly income change (INR)"
            valueRupees={monthlyIncomeDelta}
            min={-50000}
            max={100000}
            step={2500}
            onChange={setMonthlyIncomeDelta}
          />
          <SliderControl
            id="sl-free"
            label="Freelance income change (INR)"
            valueRupees={freelanceDelta}
            min={-30000}
            max={80000}
            step={2500}
            onChange={setFreelanceDelta}
          />
          <SliderControl
            id="sl-disc"
            label="Discretionary spend change (INR)"
            valueRupees={discretionaryDelta}
            min={-30000}
            max={30000}
            step={1000}
            onChange={setDiscretionaryDelta}
          />
          <SliderControl
            id="sl-sav"
            label="Monthly savings allocation (INR)"
            valueRupees={savingsAlloc}
            min={0}
            max={80000}
            step={2500}
            onChange={setSavingsAlloc}
          />
          <SliderControl
            id="sl-tax"
            label="Monthly tax reserve allocation (INR)"
            valueRupees={taxReserveAlloc}
            min={0}
            max={60000}
            step={2500}
            onChange={setTaxReserveAlloc}
          />
          <SliderControl
            id="sl-ded"
            label="Eligible deduction assumption (INR)"
            valueRupees={deductionAssumption}
            min={75000}
            max={250000}
            step={5000}
            onChange={setDeductionAssumption}
          />
          <SliderControl
            id="sl-contrib"
            label="Eligible contribution assumption (INR)"
            valueRupees={contributionAssumption}
            min={0}
            max={150000}
            step={2500}
            onChange={setContributionAssumption}
          />
          <SliderControl
            id="sl-mincash"
            label="Minimum required cash reserve (INR)"
            valueRupees={minCashReserve}
            min={200000}
            max={1000000}
            step={25000}
            onChange={setMinCashReserve}
          />
        </section>

        <section aria-label="Simulation results" className="space-y-5 lg:col-span-7">
          <div className="grid gap-4 sm:grid-cols-2">
            <FinancialMetricCard
              label="Baseline Monthly Cash Flow"
              amountMinor={baselineMonthlyCashFlowMinor}
              provenance="observed"
              footnote="December 2026 observed"
            />
            <FinancialMetricCard
              label="Proposed Monthly Cash Flow"
              amountMinor={proposedMonthlyCashFlowMinor}
              provenance="simulated"
              footnote="After income & discretionary adjustments"
            />
            <FinancialMetricCard
              label="Estimated Tax Impact (Illustrative)"
              amountMinor={estimatedTaxImpactMinor}
              provenance="simulated"
              footnote="Negative indicates illustrative tax reduction"
            />
            <FinancialMetricCard
              label="Projected Available Liquidity"
              amountMinor={proposedQuarterlyLiquidityMinor}
              provenance="simulated"
              footnote={
                liquidityBreached
                  ? 'Warning: Below minimum cash reserve'
                  : 'Satisfies minimum cash reserve'
              }
            />
          </div>

          <div className="rounded-lg border border-border bg-surface p-5 shadow-xs">
            <h2 className="text-sm font-semibold text-text-primary">Goal & Constraint Impact</h2>
            <ul className="mt-3 space-y-2 text-xs text-text-secondary">
              <li>
                <strong>Minimum Cash Reserve:</strong>{' '}
                {liquidityBreached ? (
                  <span className="font-medium text-negative">
                    Breached (₹{(proposedQuarterlyLiquidityMinor / 100).toLocaleString('en-IN')} vs ₹
                    {minCashReserve.toLocaleString('en-IN')} floor)
                  </span>
                ) : (
                  <span className="font-medium text-positive">
                    Protected (buffer above ₹{minCashReserve.toLocaleString('en-IN')})
                  </span>
                )}
              </li>
              <li>
                <strong>Advance Tax Reserve Goal:</strong> At ₹
                {taxReserveAlloc.toLocaleString('en-IN')}/mo, the ₹45,000 Q4 shortfall closes in{' '}
                {taxReserveAlloc > 0 ? Math.ceil(45000 / taxReserveAlloc) : '—'} month(s).
              </li>
              <li>
                <strong>Emergency Buffer Goal:</strong> Monthly savings allocation adds ₹
                {savingsAlloc.toLocaleString('en-IN')}/mo toward the ₹7,50,000 target.
              </li>
            </ul>
          </div>
        </section>
      </div>

      {/* Strategy Comparison Cards */}
      <section className="space-y-3">
        <div>
          <h2 className="text-base font-semibold text-text-primary">
            Strategy Comparison & Saved Scenarios
          </h2>
          <p className="text-xs text-text-secondary">
            Compare Conservative, Balanced, and Higher-Benefit strategies or promote a strategy to Action Centre
          </p>
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          {scenarios.map((scen) => (
            <article
              key={scen.id}
              className="flex flex-col justify-between rounded-lg border border-border bg-surface p-5 shadow-xs"
            >
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-text-primary">{scen.name}</h3>
                    <span className="text-[11px] capitalize text-text-secondary">
                      {scen.strategyType.replace('_', ' ')} strategy
                    </span>
                  </div>
                  <FinancialStatusIndicator label="Simulated" tone="warning" />
                </div>

                <div className="grid grid-cols-2 gap-2 rounded-md bg-bg p-3 text-xs">
                  <div>
                    <p className="text-text-secondary">Net Benefit</p>
                    <FinancialValue
                      amountMinor={scen.projectedNetBenefitMinor}
                      showSign
                      className="font-semibold text-positive"
                    />
                  </div>
                  <div>
                    <p className="text-text-secondary">Tax Impact</p>
                    <FinancialValue amountMinor={scen.taxImpactMinor} className="font-semibold" />
                  </div>
                </div>

                <div className="space-y-2 text-xs">
                  <div>
                    <p className="font-semibold text-text-primary">Proposed actions</p>
                    <ul className="mt-1 list-disc space-y-0.5 pl-4 text-text-secondary">
                      {scen.proposedActions.map((a) => (
                        <li key={a}>{a}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <p className="font-semibold text-text-primary">Assumptions & constraints</p>
                    <p className="mt-0.5 text-text-secondary">
                      {scen.assumptions.join(' · ')} ({scen.constraints.join(', ')})
                    </p>
                  </div>
                  <div>
                    <p className="font-semibold text-text-primary">Potential disadvantages</p>
                    <p className="mt-0.5 text-text-secondary">{scen.disadvantages.join(' · ')}</p>
                  </div>
                </div>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
                <div className="flex items-center gap-1">
                  <Button
                    variant="ghost"
                    size="sm"
                    aria-label={`Duplicate ${scen.name}`}
                    onClick={() => {
                      const { id: _id, ...rest } = scen;
                      saveScenario({ ...rest, name: `${scen.name} (Copy)` });
                      pushToast({ title: 'Scenario duplicated', tone: 'info' });
                    }}
                  >
                    <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    aria-label={`Rename ${scen.name}`}
                    onClick={() => {
                      const next = window.prompt('Rename scenario:', scen.name);
                      if (next?.trim()) renameScenario(scen.id, next.trim());
                    }}
                  >
                    Rename
                  </Button>
                  {scenarios.length > 1 && (
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label={`Delete ${scen.name}`}
                      onClick={() => deleteScenario(scen.id)}
                    >
                      <Trash2 className="h-3.5 w-3.5 text-negative" aria-hidden="true" />
                    </Button>
                  )}
                </div>

                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => handleSendToActionCentre(scen)}
                >
                  <Send className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Action Centre</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </div>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}
