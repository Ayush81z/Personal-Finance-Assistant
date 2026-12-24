import { formatCurrency } from '@/lib/currency';
import { PROMPT_TEMPLATES } from '@/services/promptTemplates';
import type {
  AssistantMessage,
  ContentDraft,
  ContentTemplateType,
  FinancialAction,
  FinancialDocument,
  FinancialScenario,
  ForecastRisk,
  GeneratedReport,
  IncomeSource,
  OverviewSummary,
  RecurringCommitment,
  ReportSectionId,
  ReportType,
  TaxDeductionItem,
  TaxEstimate,
  Transaction,
} from '@/types/financial';

export interface GroundedFinancialContext {
  overviewFy: OverviewSummary;
  overviewMonth: OverviewSummary;
  twinPosition: {
    totalAssets: number;
    totalLiabilities: number;
    netWorth: number;
    availableCash: number;
  };
  taxEstimate: TaxEstimate;
  taxDeductions: TaxDeductionItem[];
  forecastRisks: ForecastRisk[];
  incomeSources: IncomeSource[];
  recurringCommitments: RecurringCommitment[];
  transactions: Transaction[];
  documents: FinancialDocument[];
  scenarios: FinancialScenario[];
  actions: FinancialAction[];
}

export function buildSimulatedAssistantReply(
  question: string,
  ctx: GroundedFinancialContext,
  attachedLabels: string[] = [],
): AssistantMessage {
  const q = question.toLowerCase();
  const id = `msg_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
  const createdAt = new Date().toISOString();
  const reserveShortage = Math.max(
    0,
    ctx.taxEstimate.targetTaxReserveMinor - ctx.taxEstimate.currentTaxReserveMinor,
  );

  // Reference prompt template version internally
  void PROMPT_TEMPLATES.qa.version;

  if (q.includes('tax') || q.includes('reserve') || q.includes('shortage') || q.includes('tds')) {
    return {
      id,
      role: 'assistant',
      createdAt,
      attachedContextLabels: attachedLabels,
      content: `Based on your ${ctx.taxEstimate.financialYear} profile (illustrative rule version ${ctx.taxEstimate.ruleVersion}), your estimated annual tax liability is ${formatCurrency(ctx.taxEstimate.estimatedAnnualLiabilityMinor)}. With ${formatCurrency(ctx.taxEstimate.taxWithheldMinor)} already withheld as TDS, the estimated remaining tax payable is ${formatCurrency(ctx.taxEstimate.outstandingObligationMinor)}.\n\nYour SBI Tax Reserve Vault currently holds ${formatCurrency(ctx.taxEstimate.currentTaxReserveMinor)} against a ${formatCurrency(ctx.taxEstimate.targetTaxReserveMinor)} target, leaving a ${formatCurrency(reserveShortage)} shortfall ahead of the 15 Mar 2027 Q4 advance tax deadline.`,
      table: {
        headers: ['Tax Component', 'Amount (INR)', 'Provenance'],
        rows: [
          ['Estimated Taxable Income', formatCurrency(ctx.taxEstimate.estimatedTaxableIncomeMinor), 'Simulated'],
          ['Estimated Annual Liability', formatCurrency(ctx.taxEstimate.estimatedAnnualLiabilityMinor), 'Simulated'],
          ['TDS Withheld YTD', formatCurrency(ctx.taxEstimate.taxWithheldMinor), 'Observed'],
          ['Remaining Tax Payable', formatCurrency(ctx.taxEstimate.outstandingObligationMinor), 'Simulated'],
          ['Tax Reserve Shortfall', formatCurrency(reserveShortage), 'Calculated'],
        ],
      },
      assumptions: [
        'Tax figures are illustrative Stage 1 estimates and do not replace a registered Chartered Accountant.',
        'Section 80D health insurance (₹18,500) remains marked Potential until supporting receipt is verified.',
      ],
      references: ['Tax Centre (FY2026-27)', 'SBI Tax Reserve Vault', 'Payslip TDS Records'],
      actions: [
        {
          label: 'Explore solutions in Scenario Lab',
          route: '/scenario-lab',
          state: {
            preset: {
              problemTitle: `Close ${formatCurrency(reserveShortage)} Q4 Advance Tax Reserve Shortfall`,
              discretionaryDeltaMinor: -1000000,
              taxReserveAllocationMinor: 2000000,
              minCashReserveMinor: 60000000,
            },
          },
        },
        { label: 'View tax breakdown', route: '/tax-centre' },
      ],
    };
  }

  if (q.includes('net worth') || q.includes('position') || q.includes('assets') || q.includes('liabilities')) {
    return {
      id,
      role: 'assistant',
      createdAt,
      attachedContextLabels: attachedLabels,
      content: `Your Current Net Worth stands at ${formatCurrency(ctx.twinPosition.netWorth)}, calculated as Total Assets of ${formatCurrency(ctx.twinPosition.totalAssets)} minus Recorded Liabilities of ${formatCurrency(ctx.twinPosition.totalLiabilities)}. Immediate Available Cash across checking and savings accounts is ${formatCurrency(ctx.twinPosition.availableCash)}.\n\nNote that your projected remaining tax obligation (${formatCurrency(ctx.taxEstimate.outstandingObligationMinor)}) is tracked separately from current net worth so observed balances are not mixed with future estimates.`,
      table: {
        headers: ['Position Metric', 'Amount (INR)', 'Source'],
        rows: [
          ['Total Assets', formatCurrency(ctx.twinPosition.totalAssets), 'Accounts + Declared Assets'],
          ['Recorded Liabilities', formatCurrency(ctx.twinPosition.totalLiabilities), 'Credit Card + Declared Loans'],
          ['Current Net Worth', formatCurrency(ctx.twinPosition.netWorth), 'Calculated'],
          ['Available Cash', formatCurrency(ctx.twinPosition.availableCash), 'Checking & Savings'],
        ],
      },
      assumptions: ['Bank and investment accounts are not double-counted against declared assets.'],
      references: ['Financial Digital Twin', 'Connected Accounts'],
      actions: [
        { label: 'Inspect financial position', route: '/financial-twin' },
        { label: 'Generate Assets & Liabilities report', route: '/reports' },
      ],
    };
  }

  if (q.includes('expenditure') || q.includes('spend') || q.includes('expense') || q.includes('increased')) {
    return {
      id,
      role: 'assistant',
      createdAt,
      attachedContextLabels: attachedLabels,
      content: `For ${ctx.overviewMonth.periodLabel}, your observed consumption expenditure is ${formatCurrency(ctx.overviewMonth.totalExpenditureMinor)} (${ctx.overviewMonth.expenditureDeltaPercent.toFixed(1)}% ${ctx.overviewMonth.comparisonLabel}). Internal transfers and your ₹25,000 PPF/Index SIP allocation are excluded from consumption expenditure.\n\nThree transactions in your ledger are currently flagged as "Needs review" (including Cloud Sandbox Hosting and Family Floater Health Insurance), which may affect category totals once confirmed.`,
      assumptions: [
        'Only essential, discretionary, and recurring consumption expenses are included.',
        'Internal transfers and investment allocations are excluded.',
      ],
      references: ['Transactions Ledger', 'Income & Expenses Analytics'],
      actions: [
        { label: 'Review transactions', route: '/transactions' },
        { label: 'Open Income & Expenses', route: '/income-expenses' },
      ],
    };
  }

  if (q.includes('afford') || q.includes('commitment') || q.includes('prioritise') || q.includes('obligation')) {
    const monthlyCommitments = ctx.recurringCommitments
      .filter((c) => c.active && c.cadence === 'Monthly')
      .reduce((s, c) => s + c.amountMinor, 0);

    return {
      id,
      role: 'assistant',
      createdAt,
      attachedContextLabels: attachedLabels,
      content: `Your active monthly recurring commitments total ${formatCurrency(monthlyCommitments)} against a December observed net cash flow of ${formatCurrency(ctx.overviewMonth.netCashFlowMinor)}. Before taking on an additional recurring commitment, you should prioritise closing the ${formatCurrency(reserveShortage)} Q4 tax reserve shortfall and protecting your ₹6,00,000 minimum cash buffer during the early-January rent and card settlement cycle.`,
      table: {
        headers: ['Priority Item', 'Amount / Impact', 'Target'],
        rows: [
          ['Q4 Advance Tax Reserve Gap', formatCurrency(reserveShortage), '15 Mar 2027'],
          ['Monthly Recurring Commitments', formatCurrency(monthlyCommitments), 'Monthly'],
          ['Pending Action Proposals', `${ctx.actions.filter((a) => a.status === 'pending_approval').length} item(s)`, 'Action Centre'],
        ],
      },
      assumptions: ['Based on observed December cash flow and simulated Q4 tax reserve targets.'],
      references: ['Forecasts', 'Action Centre', 'Recurring Commitments'],
      actions: [
        { label: 'Test affordability in Scenario Lab', route: '/scenario-lab' },
        { label: 'Open Action Centre', route: '/action-centre' },
      ],
    };
  }

  return {
    id,
    role: 'assistant',
    createdAt,
    attachedContextLabels: attachedLabels,
    content: `Here is a grounded snapshot of your Fiscally Digital Twin (${ctx.taxEstimate.financialYear}):\n\n• Current Net Worth: ${formatCurrency(ctx.twinPosition.netWorth)} (Available Cash: ${formatCurrency(ctx.twinPosition.availableCash)})\n• FY YTD Income: ${formatCurrency(ctx.overviewFy.totalIncomeMinor)} · FY YTD Expenditure: ${formatCurrency(ctx.overviewFy.totalExpenditureMinor)}\n• Estimated Tax Liability: ${formatCurrency(ctx.taxEstimate.estimatedAnnualLiabilityMinor)} (Reserve shortfall: ${formatCurrency(reserveShortage)})\n• Data Completeness: ${ctx.overviewFy.dataCompletenessPercent}%`,
    assumptions: [
      'Simulated preview grounded in your current central FinancialStore state.',
      'No financial records were modified.',
    ],
    references: ['Overview', 'Financial Digital Twin', 'Tax Centre'],
    actions: [
      { label: 'View Tax Centre', route: '/tax-centre' },
      { label: 'Open Scenario Lab', route: '/scenario-lab' },
    ],
  };
}

export function buildSimulatedReport(
  reportType: ReportType,
  periodLabel: string,
  sections: ReportSectionId[],
  ctx: GroundedFinancialContext,
): Omit<GeneratedReport, 'id'> {
  void PROMPT_TEMPLATES.report.version;

  const titleMap: Record<ReportType, string> = {
    monthly_summary: 'Monthly Financial Summary',
    quarterly_review: 'Quarterly Financial Review',
    annual_report: 'Annual Financial Overview',
    tax_readiness: 'Tax Readiness Report',
    cash_flow_forecast: 'Cash-Flow Forecast Report',
    assets_liabilities: 'Assets & Liabilities Statement',
    action_progress: 'Financial Action Progress Report',
    custom: 'Custom Financial Report',
  };

  const reserveGap = Math.max(
    0,
    ctx.taxEstimate.targetTaxReserveMinor - ctx.taxEstimate.currentTaxReserveMinor,
  );
  const missingDocs = ctx.documents.filter((d) => d.status === 'missing');

  return {
    title: `${titleMap[reportType]} — ${periodLabel}`,
    reportType,
    periodLabel,
    sections,
    generatedAt: new Date().toISOString().slice(0, 10),
    executiveSummary: `For ${periodLabel}, observed FY YTD income is ${formatCurrency(ctx.overviewFy.totalIncomeMinor)} against consumption expenditure of ${formatCurrency(ctx.overviewFy.totalExpenditureMinor)}, yielding a net cash flow of ${formatCurrency(ctx.overviewFy.netCashFlowMinor)}. Current Net Worth is ${formatCurrency(ctx.twinPosition.netWorth)} with ${formatCurrency(ctx.twinPosition.availableCash)} in immediate available cash.`,
    findings: [
      `Observed Net Worth: ${formatCurrency(ctx.twinPosition.netWorth)} (Assets ${formatCurrency(ctx.twinPosition.totalAssets)} − Liabilities ${formatCurrency(ctx.twinPosition.totalLiabilities)}).`,
      `Illustrative FY Tax Liability: ${formatCurrency(ctx.taxEstimate.estimatedAnnualLiabilityMinor)}; TDS withheld YTD is ${formatCurrency(ctx.taxEstimate.taxWithheldMinor)}; tax reserve shortfall is ${formatCurrency(reserveGap)}.`,
      `${missingDocs.length} missing tax document(s) and ${ctx.transactions.filter((t) => t.reviewStatus === 'needs_review').length} transaction(s) pending review affect data completeness (${ctx.overviewFy.dataCompletenessPercent}%).`,
    ],
    assumptions: [
      'Actual ledger figures (Observed/Imported) are kept strictly separate from simulated tax and forecast estimates.',
      'Internal transfers and investment allocations are excluded from consumption expenditure.',
    ],
    nextSteps: [
      'Upload missing Form 16A certificate for Q3 Northstar Advisory.',
      'Review flagged transactions (Cloud Hosting, Health Insurance 80D candidate).',
      `Approve or simulate the ${formatCurrency(reserveGap)} tax reserve transfer before 15 Mar 2027.`,
    ],
    provenance: 'simulated',
  };
}

export function buildSimulatedContentDraft(
  templateType: ContentTemplateType,
  tone: ContentDraft['tone'],
  detailLevel: ContentDraft['detailLevel'],
  extraInstructions: string,
  ctx: GroundedFinancialContext,
): Omit<ContentDraft, 'id'> {
  void PROMPT_TEMPLATES.content.version;

  const reserveGap = Math.max(
    0,
    ctx.taxEstimate.targetTaxReserveMinor - ctx.taxEstimate.currentTaxReserveMinor,
  );
  const missingDoc = ctx.documents.find((d) => d.status === 'missing');
  const noteLine = extraInstructions.trim()
    ? `\nAdditional context noted: ${extraInstructions.trim()}\n`
    : '';

  const templates: Record<ContentTemplateType, { title: string; body: string }> = {
    tds_request_email: {
      title: 'Draft Email: Request for Missing Form 16A (Q3 FY 2026-27)',
      body: `Subject: Request for Form 16A TDS Certificate — Q3 FY 2026-27\n\nDear Finance / Accounts Team at Northstar Advisory,\n\nI hope this email finds you well. While reconciling my ${ctx.taxEstimate.financialYear} tax records, I noticed that the Form 16A TDS certificate for Q3 consulting retainers (recorded TDS: ₹18,000) is not yet in my file (${missingDoc ? missingDoc.title : 'Form 16A'}).\n\nCould you please share the signed Form 16A PDF at your earliest convenience so I can verify my tax credit before the 15 Mar 2027 advance tax deadline?\n${noteLine}\n[Note: Please verify client PAN/TAN details before sending. Fiscally never sends emails automatically.]\n\nBest regards,\nAarav Mehta`,
    },
    ca_communication: {
      title: 'Draft Note to Chartered Accountant — FY 2026-27 Review',
      body: `Dear CA Team,\n\nPlease find below my current ${ctx.taxEstimate.financialYear} summary from Fiscally (illustrative figures):\n\n- Observed FY YTD Income: ${formatCurrency(ctx.overviewFy.totalIncomeMinor)}\n- Observed TDS Withheld YTD: ${formatCurrency(ctx.taxEstimate.taxWithheldMinor)}\n- Current Tax Reserve (SBI Vault): ${formatCurrency(ctx.taxEstimate.currentTaxReserveMinor)} (Target: ${formatCurrency(ctx.taxEstimate.targetTaxReserveMinor)})\n- Pending Verification: Family Floater Health Insurance (₹18,500) under Section 80D and Q3 Form 16A from Northstar Advisory.\n${noteLine}\nKindly advise on Old vs New Regime suitability once the missing Form 16A is attached.`,
    },
    tax_doc_checklist: {
      title: 'Tax Document Preparation Checklist (FY 2026-27)',
      body: `FY 2026-27 Tax Readiness Checklist (${tone} · ${detailLevel})\n\n[x] Salary Payslips (Apr–Dec 2026) — FinTech Systems Pvt Ltd\n[x] HDFC & ICICI Bank Statements (Apr–Dec 2026)\n[ ] Form 16A — Q3 Northstar Advisory (Missing — required for ₹18,000 TDS credit)\n[ ] Family Floater Health Insurance Receipt (₹18,500 — flagged for Section 80D verification)\n[ ] PPF Deposit Confirmation for remaining ₹37,500 Section 80C headroom${noteLine}`,
    },
    action_checklist: {
      title: 'Prioritised Financial Action Checklist',
      body: `1. Close ${formatCurrency(reserveGap)} tax reserve shortfall before 15 Mar 2027.\n2. Review ${ctx.transactions.filter((t) => t.reviewStatus === 'needs_review').length} flagged transactions in Transactions.\n3. Upload missing Q3 Form 16A certificate.\n4. Confirm Balanced Strategy in Scenario Lab and approve action items in Action Centre.${noteLine}`,
    },
    invoice_reminder: {
      title: 'Draft Invoice Payment Reminder — Freelance Retainer',
      body: `Subject: Gentle Reminder: Invoice Settlement for Consulting Services\n\nHello,\n\nI am writing to follow up on the outstanding consulting retainer invoice for ${ctx.taxEstimate.financialYear}. Please let me know the expected settlement date and confirm if TDS has been deducted.\n${noteLine}\nBest regards,\nAarav Mehta`,
    },
    planning_summary: {
      title: 'Personal Financial Planning Summary',
      body: `Current Net Worth: ${formatCurrency(ctx.twinPosition.netWorth)}\nAvailable Cash: ${formatCurrency(ctx.twinPosition.availableCash)}\nFY YTD Net Cash Flow: ${formatCurrency(ctx.overviewFy.netCashFlowMinor)}\n\nFocus Areas:\n1. Maintain ≥ ₹6,00,000 liquidity floor through early-January obligations.\n2. Fund the ${formatCurrency(reserveGap)} Q4 advance tax reserve gap.\n3. Review Section 80C/80D documentation before March 2027.${noteLine}`,
    },
    spend_reduction_plan: {
      title: 'Discretionary Expenditure Optimisation Plan',
      body: `Based on observed FY YTD spending, trimming discretionary outlays by ₹8,000–₹10,000/month frees ₹24,000–₹30,000 over Q4, directly covering over half of your ${formatCurrency(reserveGap)} tax reserve shortfall without touching your emergency buffer.${noteLine}`,
    },
    prep_guide: {
      title: 'Personalised Year-End Financial Preparation Guide',
      body: `Step 1: Reconcile all December–February bank statements.\nStep 2: Collect Form 16A certificates from all freelance clients.\nStep 3: Decide on PPF/NPS top-ups in Scenario Lab before 25 Mar 2027.\nStep 4: Settle Q4 advance tax by 15 Mar 2027.${noteLine}`,
    },
  };

  const chosen = templates[templateType];
  return {
    title: chosen.title,
    templateType,
    tone,
    detailLevel,
    body: chosen.body,
    updatedAt: new Date().toISOString().slice(0, 10),
    provenance: 'simulated',
  };
}
