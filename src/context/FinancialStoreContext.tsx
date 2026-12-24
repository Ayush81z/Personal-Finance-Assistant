import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import {
  MOCK_ACCOUNTS,
  MOCK_ACTIONS,
  MOCK_ASSETS_LIABILITIES,
  MOCK_BASE_SNAPSHOTS_FY26_27,
  MOCK_CLUSTER_INSIGHTS,
  MOCK_DATA_SOURCES,
  MOCK_DOCUMENTS,
  MOCK_FINANCIAL_GOALS,
  MOCK_FORECAST_RISKS,
  MOCK_IMPORT_JOBS,
  MOCK_INCOME_SOURCES,
  MOCK_PRIORITIES,
  MOCK_RECURRING_COMMITMENTS,
  MOCK_SCENARIOS,
  MOCK_TAX_DEDUCTIONS,
  MOCK_TAX_ESTIMATE,
  MOCK_TRANSACTIONS,
  MOCK_TWIN_TIMELINE,
  MOCK_USER,
} from '@/mocks/financialProfile';
import {
  computeOverviewSummary,
  computeTwinPosition,
  partitionDuplicateTransactions,
  reconcileSnapshotsWithTransactions,
} from '@/services/financialStoreLogic';
import type { GroundedFinancialContext } from '@/services/genAiService';
import type {
  AssetLiabilityItem,
  AssistantConversation,
  AssistantMessage,
  ContentDraft,
  DataSource,
  DocumentCategory,
  FinancialAccount,
  FinancialAction,
  FinancialDocument,
  FinancialGoal,
  FinancialPreferences,
  FinancialPriority,
  FinancialScenario,
  FinancialSnapshot,
  FinancialYearId,
  ForecastRisk,
  GeneratedReport,
  ImportJob,
  IncomeSource,
  LinkedRecordType,
  OverviewPeriod,
  OverviewSummary,
  RecurringCommitment,
  ReviewStatus,
  SimulatedClusterInsight,
  TaxDeductionItem,
  TaxEstimate,
  Transaction,
  TwinTimelineEvent,
  User,
} from '@/types/financial';

export interface DocumentUploadPayload {
  title: string;
  category: DocumentCategory;
  financialPeriod?: string;
  fileSizeLabel: string;
  mimeType?: string;
  sourceName: string;
  previewDataUrl?: string;
  previewText?: string;
  linkedRecordId?: string;
  linkedRecordType?: LinkedRecordType;
  linkedRecordLabel?: string;
  importedTransactions?: Transaction[];
}

export interface FinancialStoreContextValue {
  user: User;
  updateUser: (patch: Partial<Omit<User, 'id'>>) => void;
  preferences: FinancialPreferences;
  updatePreferences: (patch: Partial<FinancialPreferences>) => void;
  resetSyntheticSandbox: () => void;
  financialYear: FinancialYearId;
  setFinancialYear: (fy: FinancialYearId) => void;
  accounts: FinancialAccount[];
  transactions: Transaction[];
  incomeSources: IncomeSource[];
  assetsLiabilities: AssetLiabilityItem[];
  recurringCommitments: RecurringCommitment[];
  goals: FinancialGoal[];
  snapshots: FinancialSnapshot[];
  timeline: TwinTimelineEvent[];
  clusterInsights: SimulatedClusterInsight[];
  documents: FinancialDocument[];
  dataSources: DataSource[];
  importJobs: ImportJob[];
  taxEstimate: TaxEstimate;
  taxDeductions: TaxDeductionItem[];
  forecastRisks: ForecastRisk[];
  scenarios: FinancialScenario[];
  priorities: FinancialPriority[];
  actions: FinancialAction[];
  twinPosition: ReturnType<typeof computeTwinPosition>;
  getOverviewSummary: (period: OverviewPeriod) => OverviewSummary;

  // Unified mutations
  addTransaction: (txn: Omit<Transaction, 'id' | 'provenance' | 'sourceKind'>) => Transaction;
  updateTransaction: (
    id: string,
    patch: Partial<Omit<Transaction, 'id'>>,
  ) => void;
  bulkUpdateTransactions: (ids: string[], category: string, reviewStatus?: ReviewStatus) => void;

  registerDocumentUpload: (payload: DocumentUploadPayload) => {
    document: FinancialDocument;
    importedCount: number;
    duplicatesSkipped: number;
  };

  addIncomeSource: (
    source: Omit<IncomeSource, 'id' | 'sharePercent' | 'provenance' | 'active'>,
  ) => IncomeSource;
  updateIncomeSource: (id: string, patch: Partial<Omit<IncomeSource, 'id'>>) => void;

  addCommitment: (
    item: Omit<RecurringCommitment, 'id' | 'provenance' | 'active'>,
  ) => RecurringCommitment;
  updateCommitment: (id: string, patch: Partial<Omit<RecurringCommitment, 'id'>>) => void;

  addAccount: (
    account: Omit<FinancialAccount, 'id' | 'lastSyncedAt' | 'provenance'>,
  ) => FinancialAccount;
  updateAccount: (id: string, patch: Partial<Omit<FinancialAccount, 'id'>>) => void;

  addAssetOrLiability: (
    item: Omit<AssetLiabilityItem, 'id' | 'provenance'>,
  ) => AssetLiabilityItem;
  updateAssetOrLiability: (id: string, patch: Partial<Omit<AssetLiabilityItem, 'id'>>) => void;

  addGoal: (goal: Omit<FinancialGoal, 'id' | 'statusLabel'>) => FinancialGoal;
  updateGoal: (id: string, patch: Partial<Omit<FinancialGoal, 'id'>>) => void;

  verifyTaxDeduction: (id: string) => void;
  saveScenario: (scenario: Omit<FinancialScenario, 'id'>) => FinancialScenario;
  renameScenario: (id: string, name: string) => void;
  deleteScenario: (id: string) => void;

  proposeAction: (action: Omit<FinancialAction, 'id'>) => FinancialAction;
  updateActionStatus: (
    id: string,
    status: FinancialAction['status'],
    observedImpactMinor?: number,
    verificationNote?: string,
  ) => void;

  // GenAI Workspace state
  conversations: AssistantConversation[];
  reports: GeneratedReport[];
  contentDrafts: ContentDraft[];
  getGroundedContext: () => GroundedFinancialContext;
  createConversation: (title?: string) => AssistantConversation;
  renameConversation: (id: string, title: string) => void;
  deleteConversation: (id: string) => void;
  appendConversationMessages: (id: string, messages: AssistantMessage[]) => void;
  saveReport: (report: Omit<GeneratedReport, 'id'>) => GeneratedReport;
  renameReport: (id: string, title: string) => void;
  deleteReport: (id: string) => void;
  saveContentDraft: (draft: Omit<ContentDraft, 'id'>) => ContentDraft;
  deleteContentDraft: (id: string) => void;
  updateDocument: (id: string, patch: Partial<Omit<FinancialDocument, 'id'>>) => void;
  updateDataSource: (id: string, patch: Partial<Omit<DataSource, 'id'>>) => void;
}

const FinancialStoreContext = createContext<FinancialStoreContextValue | null>(null);

function makeId(prefix: string) {
  return `${prefix}_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
}

export function FinancialStoreProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User>(MOCK_USER);
  const [financialYear, setFinancialYear] = useState<FinancialYearId>(MOCK_USER.financialYear);
  const [preferences, setPreferences] = useState<FinancialPreferences>({
    preferredFinancialYear: MOCK_USER.financialYear,
    displayCurrency: 'INR',
    minCashReserveMinor: 60000000,
    emergencyFundTargetMinor: 75000000,
    planningStyle: 'balanced',
    obligationAlertsEnabled: true,
    aiGroundingEnabled: true,
  });
  const [accounts, setAccounts] = useState<FinancialAccount[]>(MOCK_ACCOUNTS);
  const [transactions, setTransactions] = useState<Transaction[]>(MOCK_TRANSACTIONS);
  const [incomeSources, setIncomeSources] = useState<IncomeSource[]>(MOCK_INCOME_SOURCES);
  const [assetsLiabilities, setAssetsLiabilities] =
    useState<AssetLiabilityItem[]>(MOCK_ASSETS_LIABILITIES);
  const [recurringCommitments, setRecurringCommitments] =
    useState<RecurringCommitment[]>(MOCK_RECURRING_COMMITMENTS);
  const [goals, setGoals] = useState<FinancialGoal[]>(MOCK_FINANCIAL_GOALS);
  const [documents, setDocuments] = useState<FinancialDocument[]>(MOCK_DOCUMENTS);
  const [dataSources, setDataSources] = useState<DataSource[]>(MOCK_DATA_SOURCES);
  const [importJobs, setImportJobs] = useState<ImportJob[]>(MOCK_IMPORT_JOBS);
  const [timeline, setTimeline] = useState<TwinTimelineEvent[]>(MOCK_TWIN_TIMELINE);
  const [taxDeductions, setTaxDeductions] = useState<TaxDeductionItem[]>(MOCK_TAX_DEDUCTIONS);
  const [scenarios, setScenarios] = useState<FinancialScenario[]>(MOCK_SCENARIOS);
  const [actions, setActions] = useState<FinancialAction[]>(MOCK_ACTIONS);
  const [conversations, setConversations] = useState<AssistantConversation[]>([
    {
      id: 'conv_default',
      title: 'FY 2026-27 Tax & Cash-Flow Review',
      updatedAt: '2026-12-23T14:20:00+05:30',
      messages: [
        {
          id: 'msg_welcome',
          role: 'assistant',
          createdAt: '2026-12-23T14:20:00+05:30',
          content:
            'I am connected to your Financial Digital Twin, Tax Centre, Forecasts, and Action Centre (Simulated Preview). Ask a question below or select a suggested prompt grounded in your current FY 2026-27 data.',
          assumptions: [
            'Responses are simulated in Stage 1 and grounded in your current synthetic FinancialStore.',
            'I cannot modify records or execute transactions directly.',
          ],
          references: ['Financial Digital Twin', 'Tax Centre (FY2026-27)'],
        },
      ],
    },
  ]);
  const [reports, setReports] = useState<GeneratedReport[]>([
    {
      id: 'rep_initial',
      title: 'Tax Readiness Report — FY 2026-27 YTD',
      reportType: 'tax_readiness',
      periodLabel: 'FY 2026-27 YTD (Apr–Dec)',
      sections: ['executive_summary', 'tax_obligations', 'risks', 'recommended_actions'],
      generatedAt: '2026-12-23',
      executiveSummary:
        'Illustrative FY 2026-27 tax readiness summary covering observed salary/freelance inflows, ₹3,59,500 YTD TDS withheld, and a ₹45,000 tax reserve shortfall ahead of 15 Mar 2027.',
      findings: [
        'Estimated Annual Tax Liability: ₹5,68,000 (illustrative); Remaining Payable: ₹2,08,500.',
        'Current SBI Tax Reserve Vault: ₹1,95,000 against ₹2,40,000 target.',
      ],
      assumptions: ['Illustrative Stage 1 tax figures; does not replace a registered CA.'],
      nextSteps: ['Upload missing Form 16A for Q3 Northstar Advisory.', 'Review Scenario Lab strategies.'],
      provenance: 'simulated',
    },
  ]);
  const [contentDrafts, setContentDrafts] = useState<ContentDraft[]>([]);

  const snapshots = useMemo(
    () => reconcileSnapshotsWithTransactions(MOCK_BASE_SNAPSHOTS_FY26_27, transactions),
    [transactions],
  );

  const twinPosition = useMemo(
    () => computeTwinPosition(accounts, assetsLiabilities),
    [accounts, assetsLiabilities],
  );

  const appendTimeline = useCallback((event: Omit<TwinTimelineEvent, 'id' | 'timestamp'>) => {
    setTimeline((prev) => [
      {
        ...event,
        id: makeId('evt'),
        timestamp: new Date().toISOString(),
      },
      ...prev,
    ]);
  }, []);

  const getOverviewSummary = useCallback(
    (period: OverviewPeriod) =>
      computeOverviewSummary({
        period,
        fy: financialYear,
        snapshots,
        taxEstimate: MOCK_TAX_ESTIMATE,
        sources: dataSources,
        documents,
        transactions,
      }),
    [financialYear, snapshots, dataSources, documents, transactions],
  );

  const addTransaction = useCallback(
    (txn: Omit<Transaction, 'id' | 'provenance' | 'sourceKind'>) => {
      const created: Transaction = {
        ...txn,
        id: makeId('txn'),
        sourceKind: 'manual',
        provenance: 'user_declared',
      };
      setTransactions((prev) => [created, ...prev]);
      appendTimeline({
        title: `Manual transaction recorded: ${created.description}`,
        detail: `${created.category} (${created.accountName})`,
        source: 'User Declaration',
        impactLabel: `₹${(Math.abs(created.amountMinor) / 100).toLocaleString('en-IN')}`,
        tone: created.transactionType === 'income' ? 'positive' : 'neutral',
      });
      return created;
    },
    [appendTimeline],
  );

  const updateTransaction = useCallback((id: string, patch: Partial<Omit<Transaction, 'id'>>) => {
    setTransactions((prev) => prev.map((t) => (t.id === id ? { ...t, ...patch } : t)));
  }, []);

  const bulkUpdateTransactions = useCallback(
    (ids: string[], category: string, reviewStatus: ReviewStatus = 'corrected') => {
      setTransactions((prev) =>
        prev.map((t) => (ids.includes(t.id) ? { ...t, category, reviewStatus } : t)),
      );
    },
    [],
  );

  const registerDocumentUpload = useCallback(
    (payload: DocumentUploadPayload) => {
      const docId = makeId('doc');
      const jobId = makeId('job');
      const doc: FinancialDocument = {
        id: docId,
        title: payload.title,
        category: payload.category,
        financialPeriod: payload.financialPeriod ?? 'Dec 2026',
        uploadedAt: new Date().toISOString().slice(0, 10),
        status: 'verified',
        fileSizeLabel: payload.fileSizeLabel,
        mimeType: payload.mimeType,
        sourceName: payload.sourceName,
        previewDataUrl: payload.previewDataUrl,
        previewText: payload.previewText,
        importJobId:
          payload.importedTransactions && payload.importedTransactions.length > 0 && !payload.linkedRecordId
            ? jobId
            : undefined,
        linkedRecordId: payload.linkedRecordId,
        linkedRecordType: payload.linkedRecordType,
        linkedRecordLabel: payload.linkedRecordLabel,
      };
      setDocuments((prev) => [doc, ...prev]);

      let importedCount = 0;
      let duplicatesSkipped = 0;

      if (payload.importedTransactions && payload.importedTransactions.length > 0 && !payload.linkedRecordId) {
        const { unique, duplicates } = partitionDuplicateTransactions(
          payload.importedTransactions,
          transactions,
        );
        importedCount = unique.length;
        duplicatesSkipped = duplicates.length;

        if (unique.length > 0) {
          setTransactions((prev) => [
            ...unique.map((u) => ({ ...u, supportingDocumentId: doc.id })),
            ...prev,
          ]);
        }

        const job: ImportJob = {
          id: jobId,
          sourceId: 'ds_upload',
          sourceName: payload.sourceName,
          documentId: docId,
          fileName: payload.title,
          documentCategory: payload.category,
          startedAt: new Date().toISOString(),
          status: duplicates.length > 0 && unique.length === 0 ? 'partially_completed' : 'completed',
          recordsParsed: payload.importedTransactions.length,
          acceptedRecords: unique.length,
          duplicatesSkipped: duplicates.length,
          reviewRequiredCount: unique.filter((u) => u.reviewStatus === 'needs_review').length,
          rejectedCount: 0,
        };
        setImportJobs((prev) => [job, ...prev]);

        setDataSources((prev) => [
          {
            id: makeId('ds'),
            name: payload.title,
            sourceType: payload.category === 'payslip' ? 'payslip_pdf' : 'bank_csv',
            associatedAccount: payload.sourceName,
            availablePeriod: payload.financialPeriod ?? 'Dec 2026',
            freshnessLabel: 'Just synced',
            lastImportAt: new Date().toISOString(),
            recordCount: unique.length,
            processingStatus: 'ready',
            qualityScorePercent: 98,
          },
          ...prev,
        ]);

        appendTimeline({
          title: `Imported ${unique.length} record(s) from ${payload.title}`,
          detail:
            duplicates.length > 0
              ? `${duplicates.length} duplicate record(s) skipped to prevent double counting.`
              : 'All parsed records staged into ledger.',
          source: payload.sourceName,
          impactLabel: `+${unique.length} txns`,
          tone: 'positive',
        });
      } else {
        appendTimeline({
          title: `Document stored: ${doc.title}`,
          detail: payload.linkedRecordLabel
            ? `Linked as supporting evidence to ${payload.linkedRecordLabel} (no duplicate records created).`
            : 'Added to central document registry.',
          source: payload.sourceName,
          impactLabel: 'Document verified',
          tone: 'accent',
        });
      }

      return { document: doc, importedCount, duplicatesSkipped };
    },
    [appendTimeline, transactions],
  );

  const addIncomeSource = useCallback(
    (source: Omit<IncomeSource, 'id' | 'sharePercent' | 'provenance' | 'active'>) => {
      const created: IncomeSource = {
        ...source,
        id: makeId('inc'),
        sharePercent: 0,
        provenance: 'user_declared',
        active: true,
      };
      setIncomeSources((prev) => {
        const next = [...prev, created];
        const total = next.filter((s) => s.active).reduce((sum, s) => sum + s.ytdAmountMinor, 0);
        return next.map((s) => ({
          ...s,
          sharePercent: total > 0 ? Number(((s.ytdAmountMinor / total) * 100).toFixed(1)) : 0,
        }));
      });
      appendTimeline({
        title: `Declared income source: ${created.name}`,
        detail: `${created.paymentFrequency} expected net ₹${(created.netExpectedMinor / 100).toLocaleString('en-IN')} (does not create historical received income).`,
        source: 'User Declaration',
        impactLabel: 'Expected income',
        tone: 'accent',
      });
      return created;
    },
    [appendTimeline],
  );

  const updateIncomeSource = useCallback((id: string, patch: Partial<Omit<IncomeSource, 'id'>>) => {
    setIncomeSources((prev) => prev.map((s) => (s.id === id ? { ...s, ...patch } : s)));
  }, []);

  const addCommitment = useCallback(
    (item: Omit<RecurringCommitment, 'id' | 'provenance' | 'active'>) => {
      const created: RecurringCommitment = {
        ...item,
        id: makeId('rec'),
        provenance: 'user_declared',
        active: true,
      };
      setRecurringCommitments((prev) => [created, ...prev]);
      appendTimeline({
        title: `Declared recurring commitment: ${created.title}`,
        detail: `${created.cadence} commitment on ${created.accountName} (historical expenditure unchanged).`,
        source: 'User Declaration',
        impactLabel: `₹${(created.amountMinor / 100).toLocaleString('en-IN')}/${created.cadence.toLowerCase()}`,
        tone: 'neutral',
      });
      return created;
    },
    [appendTimeline],
  );

  const updateCommitment = useCallback(
    (id: string, patch: Partial<Omit<RecurringCommitment, 'id'>>) => {
      setRecurringCommitments((prev) => prev.map((c) => (c.id === id ? { ...c, ...patch } : c)));
    },
    [],
  );

  const addAccount = useCallback(
    (account: Omit<FinancialAccount, 'id' | 'lastSyncedAt' | 'provenance'>) => {
      const created: FinancialAccount = {
        ...account,
        id: makeId('acc'),
        lastSyncedAt: new Date().toISOString(),
        provenance: 'user_declared',
      };
      setAccounts((prev) => [...prev, created]);
      appendTimeline({
        title: `Added financial account: ${created.name}`,
        detail: `${created.institution} (${created.accountType.replace('_', ' ')})`,
        source: 'Financial Digital Twin',
        impactLabel: `₹${(created.balanceMinor / 100).toLocaleString('en-IN')}`,
        tone: 'positive',
      });
      return created;
    },
    [appendTimeline],
  );

  const updateAccount = useCallback(
    (id: string, patch: Partial<Omit<FinancialAccount, 'id'>>) => {
      setAccounts((prev) => prev.map((a) => (a.id === id ? { ...a, ...patch } : a)));
    },
    [],
  );

  const addAssetOrLiability = useCallback(
    (item: Omit<AssetLiabilityItem, 'id' | 'provenance'>) => {
      const created: AssetLiabilityItem = {
        ...item,
        id: makeId('al'),
        provenance: 'user_declared',
      };
      setAssetsLiabilities((prev) => [created, ...prev]);
      appendTimeline({
        title: `Declared ${created.kind}: ${created.name}`,
        detail: `${created.category} · ${created.liquidityLabel}`,
        source: 'Financial Digital Twin',
        impactLabel: `${created.kind === 'asset' ? '+' : '-'}₹${(created.amountMinor / 100).toLocaleString('en-IN')}`,
        tone: created.kind === 'asset' ? 'positive' : 'warning',
      });
      return created;
    },
    [appendTimeline],
  );

  const updateAssetOrLiability = useCallback(
    (id: string, patch: Partial<Omit<AssetLiabilityItem, 'id'>>) => {
      setAssetsLiabilities((prev) => prev.map((i) => (i.id === id ? { ...i, ...patch } : i)));
    },
    [],
  );

  const addGoal = useCallback(
    (goal: Omit<FinancialGoal, 'id' | 'statusLabel'>) => {
      const pct =
        goal.targetAmountMinor > 0
          ? Math.min(100, Math.round((goal.currentAmountMinor / goal.targetAmountMinor) * 100))
          : 0;
      const created: FinancialGoal = {
        ...goal,
        id: makeId('goal'),
        statusLabel: `${pct}% funded`,
      };
      setGoals((prev) => [...prev, created]);
      appendTimeline({
        title: `Added financial goal: ${created.title}`,
        detail: `Target ₹${(created.targetAmountMinor / 100).toLocaleString('en-IN')} by ${created.targetDate}`,
        source: 'Financial Digital Twin',
        impactLabel: created.statusLabel,
        tone: 'accent',
      });
      return created;
    },
    [appendTimeline],
  );

  const updateGoal = useCallback((id: string, patch: Partial<Omit<FinancialGoal, 'id'>>) => {
    setGoals((prev) =>
      prev.map((g) => {
        if (g.id !== id) return g;
        const merged = { ...g, ...patch };
        const pct =
          merged.targetAmountMinor > 0
            ? Math.min(100, Math.round((merged.currentAmountMinor / merged.targetAmountMinor) * 100))
            : 0;
        return { ...merged, statusLabel: `${pct}% funded` };
      }),
    );
  }, []);

  const verifyTaxDeduction = useCallback((id: string) => {
    setTaxDeductions((prev) =>
      prev.map((d) => (d.id === id ? { ...d, status: 'verified' } : d)),
    );
  }, []);

  const saveScenario = useCallback((scenario: Omit<FinancialScenario, 'id'>) => {
    const created: FinancialScenario = { ...scenario, id: makeId('scen') };
    setScenarios((prev) => [created, ...prev]);
    return created;
  }, []);

  const renameScenario = useCallback((id: string, name: string) => {
    setScenarios((prev) => prev.map((s) => (s.id === id ? { ...s, name } : s)));
  }, []);

  const deleteScenario = useCallback((id: string) => {
    setScenarios((prev) => prev.filter((s) => s.id !== id));
  }, []);

  const proposeAction = useCallback(
    (action: Omit<FinancialAction, 'id'>) => {
      const created: FinancialAction = { ...action, id: makeId('act') };
      setActions((prev) => [created, ...prev]);
      appendTimeline({
        title: `Action proposed: ${created.title}`,
        detail: `From ${created.sourceScenario}`,
        source: 'Scenario Lab',
        impactLabel: `₹${(created.expectedImpactMinor / 100).toLocaleString('en-IN')}`,
        tone: 'accent',
      });
      return created;
    },
    [appendTimeline],
  );

  const updateActionStatus = useCallback(
    (
      id: string,
      status: FinancialAction['status'],
      observedImpactMinor?: number,
      verificationNote?: string,
    ) => {
      setActions((prev) =>
        prev.map((a) =>
          a.id === id
            ? {
                ...a,
                status,
                observedImpactMinor: observedImpactMinor ?? a.observedImpactMinor,
                verificationNote: verificationNote ?? a.verificationNote,
              }
            : a,
        ),
      );
    },
    [],
  );

  const getGroundedContext = useCallback((): GroundedFinancialContext => {
    return {
      overviewFy: getOverviewSummary('fy'),
      overviewMonth: getOverviewSummary('monthly'),
      twinPosition,
      taxEstimate: MOCK_TAX_ESTIMATE,
      taxDeductions,
      forecastRisks: MOCK_FORECAST_RISKS,
      incomeSources,
      recurringCommitments,
      transactions,
      documents,
      scenarios,
      actions,
    };
  }, [
    getOverviewSummary,
    twinPosition,
    taxDeductions,
    incomeSources,
    recurringCommitments,
    transactions,
    documents,
    scenarios,
    actions,
  ]);

  const createConversation = useCallback((title = 'New Financial Conversation') => {
    const conv: AssistantConversation = {
      id: makeId('conv'),
      title,
      updatedAt: new Date().toISOString(),
      messages: [],
    };
    setConversations((prev) => [conv, ...prev]);
    return conv;
  }, []);

  const renameConversation = useCallback((id: string, title: string) => {
    setConversations((prev) => prev.map((c) => (c.id === id ? { ...c, title } : c)));
  }, []);

  const deleteConversation = useCallback((id: string) => {
    setConversations((prev) => prev.filter((c) => c.id !== id));
  }, []);

  const appendConversationMessages = useCallback((id: string, messages: AssistantMessage[]) => {
    setConversations((prev) =>
      prev.map((c) =>
        c.id === id
          ? {
              ...c,
              updatedAt: new Date().toISOString(),
              messages: [...c.messages, ...messages],
            }
          : c,
      ),
    );
  }, []);

  const saveReport = useCallback((report: Omit<GeneratedReport, 'id'>) => {
    const created: GeneratedReport = { ...report, id: makeId('rep') };
    setReports((prev) => [created, ...prev]);
    return created;
  }, []);

  const renameReport = useCallback((id: string, title: string) => {
    setReports((prev) => prev.map((r) => (r.id === id ? { ...r, title } : r)));
  }, []);

  const deleteReport = useCallback((id: string) => {
    setReports((prev) => prev.filter((r) => r.id !== id));
  }, []);

  const saveContentDraft = useCallback((draft: Omit<ContentDraft, 'id'>) => {
    const created: ContentDraft = { ...draft, id: makeId('draft') };
    setContentDrafts((prev) => [created, ...prev]);
    return created;
  }, []);

  const deleteContentDraft = useCallback((id: string) => {
    setContentDrafts((prev) => prev.filter((d) => d.id !== id));
  }, []);

  const updateDocument = useCallback(
    (id: string, patch: Partial<Omit<FinancialDocument, 'id'>>) => {
      setDocuments((prev) => prev.map((d) => (d.id === id ? { ...d, ...patch } : d)));
    },
    [],
  );

  const updateDataSource = useCallback((id: string, patch: Partial<Omit<DataSource, 'id'>>) => {
    setDataSources((prev) => prev.map((s) => (s.id === id ? { ...s, ...patch } : s)));
  }, []);

  const updateUser = useCallback((patch: Partial<Omit<User, 'id'>>) => {
    setUser((prev) => ({ ...prev, ...patch }));
  }, []);

  const updatePreferences = useCallback((patch: Partial<FinancialPreferences>) => {
    setPreferences((prev) => {
      const next = { ...prev, ...patch };
      if (patch.preferredFinancialYear) {
        setFinancialYear(patch.preferredFinancialYear);
      }
      return next;
    });
  }, []);

  const resetSyntheticSandbox = useCallback(() => {
    setUser(MOCK_USER);
    setFinancialYear(MOCK_USER.financialYear);
    setAccounts(MOCK_ACCOUNTS);
    setTransactions(MOCK_TRANSACTIONS);
    setIncomeSources(MOCK_INCOME_SOURCES);
    setAssetsLiabilities(MOCK_ASSETS_LIABILITIES);
    setRecurringCommitments(MOCK_RECURRING_COMMITMENTS);
    setGoals(MOCK_FINANCIAL_GOALS);
    setDocuments(MOCK_DOCUMENTS);
    setDataSources(MOCK_DATA_SOURCES);
    setImportJobs(MOCK_IMPORT_JOBS);
    setTimeline(MOCK_TWIN_TIMELINE);
    setTaxDeductions(MOCK_TAX_DEDUCTIONS);
    setScenarios(MOCK_SCENARIOS);
    setActions(MOCK_ACTIONS);
  }, []);

  const value: FinancialStoreContextValue = {
    user,
    updateUser,
    preferences,
    updatePreferences,
    resetSyntheticSandbox,
    financialYear,
    setFinancialYear,
    accounts,
    transactions,
    incomeSources,
    assetsLiabilities,
    recurringCommitments,
    goals,
    snapshots,
    timeline,
    clusterInsights: MOCK_CLUSTER_INSIGHTS,
    documents,
    dataSources,
    importJobs,
    taxEstimate: MOCK_TAX_ESTIMATE,
    taxDeductions,
    forecastRisks: MOCK_FORECAST_RISKS,
    scenarios,
    priorities: MOCK_PRIORITIES,
    actions,
    twinPosition,
    getOverviewSummary,
    addTransaction,
    updateTransaction,
    bulkUpdateTransactions,
    registerDocumentUpload,
    addIncomeSource,
    updateIncomeSource,
    addCommitment,
    updateCommitment,
    addAccount,
    updateAccount,
    addAssetOrLiability,
    updateAssetOrLiability,
    addGoal,
    updateGoal,
    verifyTaxDeduction,
    saveScenario,
    renameScenario,
    deleteScenario,
    proposeAction,
    updateActionStatus,
    conversations,
    reports,
    contentDrafts,
    getGroundedContext,
    createConversation,
    renameConversation,
    deleteConversation,
    appendConversationMessages,
    saveReport,
    renameReport,
    deleteReport,
    saveContentDraft,
    deleteContentDraft,
    updateDocument,
    updateDataSource,
  };

  return (
    <FinancialStoreContext.Provider value={value}>{children}</FinancialStoreContext.Provider>
  );
}

export function useFinancialStore() {
  const ctx = useContext(FinancialStoreContext);
  if (!ctx) {
    throw new Error('useFinancialStore must be used within FinancialStoreProvider');
  }
  return ctx;
}
