import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { accountsApi } from '@/api/accounts.api';
import { assetsApi } from '@/api/assets.api';
import { cashflowApi } from '@/api/cashflow.api';
import { categoriesApi } from '@/api/categories.api';
import { commitmentsApi } from '@/api/commitments.api';
import { documentsApi } from '@/api/documents.api';
import { formatApiErrorMessage } from '@/api/errors';
import { genaiApi } from '@/api/genai.api';
import { goalsApi } from '@/api/goals.api';
import { incomeApi } from '@/api/income.api';
import { intelligenceApi } from '@/api/intelligence.api';
import { liabilitiesApi } from '@/api/liabilities.api';
import {
  decimalStringToMinor,
  mapAccount,
  mapAsset,
  mapCommitment,
  mapDataSource,
  mapDocument,
  mapEmploymentTypeToBackend,
  mapGoal,
  mapImportBatch,
  mapIncomeSource,
  mapLiability,
  mapTransaction,
  mapUserProfileAndPreferences,
  minorToDecimalString,
} from '@/api/mappers';
import { overviewApi } from '@/api/overview.api';
import { sourcesApi } from '@/api/sources.api';
import { transactionsApi, type TransactionListParams } from '@/api/transactions.api';
import { twinApi } from '@/api/twin.api';
import { usersApi } from '@/api/users.api';
import type {
  ActionPlanResponse,
  BackendAccountType,
  BackendRecordLinkType,
  BackendTransactionType,
  CashflowSummaryResponse,
  CategoryResponse,
  FinancialReportResponse,
  FinancialScenarioResponse,
  FinancialTwinStateResponse,
  ForecastRunResponse,
  GeneratedContentResponse,
  GenerateReportRequest,
  ImportRecordResponse,
  NetWorthSnapshotItem,
  OverviewSummaryResponse,
  PaginatedResponse,
  TaxAssessmentResponse,
  TaxReserveResponse,
} from '@/api/types';
import { useAuth } from '@/context/AuthContext';
import type {
  AssetLiabilityItem,
  AssistantConversation,
  AssistantMessage,
  DataSource,
  DocumentCategory,
  FinancialAccount,
  FinancialDocument,
  FinancialGoal,
  FinancialPreferences,
  FinancialYearId,
  ImportJob,
  IncomeSource,
  LinkedRecordType,
  OverviewPeriod,
  RecurringCommitment,
  ReviewStatus,
  Transaction,
  TransactionType,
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

export interface TwinPositionSummary {
  totalAssetsMinor: number;
  totalLiabilitiesMinor: number;
  availableCashMinor: number;
  reservedCashMinor: number;
  netWorthMinor: number;
}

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

const DEFAULT_PREFERENCES: FinancialPreferences = {
  preferredFinancialYear: 'FY2026-27',
  displayCurrency: 'INR',
  minCashReserveMinor: 0,
  emergencyFundTargetMinor: 0,
  planningStyle: 'balanced',
  obligationAlertsEnabled: true,
  aiGroundingEnabled: true,
};

export function getFinancialYearDateRange(fy: FinancialYearId): {
  startDate: string;
  endDate: string;
} {
  if (fy === 'FY2025-26') {
    return { startDate: '2025-04-01', endDate: '2026-03-31' };
  }
  return { startDate: '2026-04-01', endDate: '2027-03-31' };
}

export function getOverviewPeriodDateRange(
  fy: FinancialYearId,
  period: OverviewPeriod,
): { startDate: string; endDate: string } {
  const fyRange = getFinancialYearDateRange(fy);
  if (period === 'fy') {
    return fyRange;
  }
  const now = new Date();
  const year = now.getFullYear();
  const month = now.getMonth();
  if (period === 'monthly') {
    const start = new Date(Date.UTC(year, month, 1));
    const end = new Date(Date.UTC(year, month + 1, 0));
    return {
      startDate: start.toISOString().slice(0, 10),
      endDate: end.toISOString().slice(0, 10),
    };
  }
  // quarterly: last 3 calendar months ending current month
  const qStartMonth = Math.floor(month / 3) * 3;
  const start = new Date(Date.UTC(year, qStartMonth, 1));
  const end = new Date(Date.UTC(year, qStartMonth + 3, 0));
  return {
    startDate: start.toISOString().slice(0, 10),
    endDate: end.toISOString().slice(0, 10),
  };
}

function mapFrontendTxnTypeToBackend(
  type: TransactionType,
  direction: 'credit' | 'debit',
): BackendTransactionType {
  if (type === 'income') return 'income';
  if (type === 'essential_expense') return 'essential_expense';
  if (type === 'discretionary_expense') return 'discretionary_expense';
  if (type === 'recurring_commitment') return 'recurring_commitment';
  if (type === 'internal_transfer') return 'internal_transfer';
  if (type === 'investment_allocation') {
    return direction === 'credit' ? 'investment_withdrawal' : 'investment_allocation';
  }
  return 'debt_repayment';
}

export interface FinancialStoreContextValue {
  user: User;
  preferences: FinancialPreferences;
  financialYear: FinancialYearId;
  setFinancialYear: (fy: FinancialYearId) => void;

  // Loading & error states
  isProfileLoading: boolean;
  profileError: string | null;
  overviewLoading: boolean;
  overviewError: string | null;
  transactionsLoading: boolean;
  transactionsError: string | null;
  cashflowLoading: boolean;
  cashflowError: string | null;
  twinLoading: boolean;
  twinError: string | null;
  documentsLoading: boolean;
  documentsError: string | null;
  sourcesLoading: boolean;
  sourcesError: string | null;
  intelligenceLoading: boolean;
  intelligenceError: string | null;

  // Authoritative PostgreSQL-backed state
  accounts: FinancialAccount[];
  categories: CategoryResponse[];
  transactions: Transaction[];
  transactionsPagination: { total: number; page: number; pageSize: number; totalPages: number };
  incomeSources: IncomeSource[];
  assetsLiabilities: AssetLiabilityItem[];
  recurringCommitments: RecurringCommitment[];
  goals: FinancialGoal[];
  documents: FinancialDocument[];
  dataSources: DataSource[];
  importJobs: ImportJob[];
  overviewSummary: OverviewSummaryResponse | null;
  cashflowSummary: CashflowSummaryResponse | null;
  twinState: FinancialTwinStateResponse | null;
  netWorthHistory: NetWorthSnapshotItem[];
  netWorthMissingNote: string | null;
  twinPosition: TwinPositionSummary;

  // Read-only intelligence & GenAI persistence
  forecastRuns: ForecastRunResponse[];
  taxAssessments: TaxAssessmentResponse[];
  taxReserves: TaxReserveResponse[];
  persistedScenarios: FinancialScenarioResponse[];
  persistedActions: ActionPlanResponse[];
  persistedReports: FinancialReportResponse[];
  persistedContent: GeneratedContentResponse[];

  // Page-scoped loaders
  loadOverviewData: (period: OverviewPeriod, force?: boolean) => Promise<void>;
  loadTransactionsData: (params?: TransactionListParams) => Promise<void>;
  loadCashflowData: (startDate?: string, endDate?: string) => Promise<void>;
  loadTwinData: (force?: boolean) => Promise<void>;
  loadDocumentsData: () => Promise<void>;
  loadSourcesData: () => Promise<void>;
  loadImportRecords: (importId: string) => Promise<PaginatedResponse<ImportRecordResponse>>;
  loadIntelligenceData: () => Promise<void>;
  generateReport: (payload: GenerateReportRequest) => Promise<FinancialReportResponse>;

  // Mutations
  updateUser: (patch: Partial<Omit<User, 'id'>>) => Promise<void>;
  updatePreferences: (patch: Partial<FinancialPreferences>) => Promise<void>;

  addTransaction: (
    txn: Omit<Transaction, 'id' | 'provenance' | 'sourceKind'> & {
      categoryId?: string | null;
      idempotencyKey?: string;
    },
  ) => Promise<Transaction>;
  createTransfer: (payload: {
    sourceAccountId: string;
    destinationAccountId: string;
    transferDate: string;
    amountMinor: number;
    description?: string;
    notes?: string;
    idempotencyKey?: string;
  }) => Promise<void>;
  updateTransaction: (
    id: string,
    patch: Partial<Omit<Transaction, 'id'>> & { categoryId?: string | null },
  ) => Promise<void>;
  archiveTransaction: (id: string) => Promise<void>;
  bulkUpdateTransactions: (
    ids: string[],
    categoryId: string,
    reviewStatus?: ReviewStatus,
  ) => Promise<void>;

  addIncomeSource: (
    source: Omit<IncomeSource, 'id' | 'sharePercent' | 'provenance' | 'active'>,
  ) => Promise<IncomeSource>;
  updateIncomeSource: (id: string, patch: Partial<Omit<IncomeSource, 'id'>>) => Promise<void>;
  archiveIncomeSource: (id: string) => Promise<void>;

  addCommitment: (
    item: Omit<RecurringCommitment, 'id' | 'provenance' | 'active'>,
  ) => Promise<RecurringCommitment>;
  updateCommitment: (id: string, patch: Partial<Omit<RecurringCommitment, 'id'>>) => Promise<void>;
  archiveCommitment: (id: string) => Promise<void>;

  addAccount: (
    account: Omit<FinancialAccount, 'id' | 'lastSyncedAt' | 'provenance'>,
  ) => Promise<FinancialAccount>;
  updateAccount: (id: string, patch: Partial<Omit<FinancialAccount, 'id'>>) => Promise<void>;
  recordAccountBalance: (accountId: string, balanceMinor: number, balanceDate: string) => Promise<void>;
  archiveAccount: (id: string) => Promise<void>;

  addAssetOrLiability: (
    item: Omit<AssetLiabilityItem, 'id' | 'provenance'>,
  ) => Promise<AssetLiabilityItem>;
  updateAssetOrLiability: (
    id: string,
    kind: 'asset' | 'liability',
    patch: Partial<Omit<AssetLiabilityItem, 'id' | 'kind'>>,
  ) => Promise<void>;
  recordAssetValuation: (assetId: string, estimatedMinor: number, valuationDate: string) => Promise<void>;
  recordLiabilityBalance: (
    liabilityId: string,
    outstandingMinor: number,
    balanceDate: string,
  ) => Promise<void>;
  archiveAssetOrLiability: (id: string, kind: 'asset' | 'liability') => Promise<void>;

  addGoal: (goal: Omit<FinancialGoal, 'id' | 'statusLabel'>) => Promise<FinancialGoal>;
  updateGoal: (id: string, patch: Partial<Omit<FinancialGoal, 'id'>>) => Promise<void>;
  allocateGoalFunds: (
    goalId: string,
    accountId: string,
    amountMinor: number,
    allocationDate: string,
  ) => Promise<void>;
  archiveGoal: (id: string) => Promise<void>;

  updateDocument: (
    id: string,
    patch: {
      originalFilename?: string;
      documentType?: DocumentCategory;
      verificationStatus?: ReviewStatus;
    },
  ) => Promise<void>;
  archiveDocument: (id: string) => Promise<void>;
  createDocumentLink: (
    documentId: string,
    recordType: BackendRecordLinkType,
    recordId: string,
  ) => Promise<void>;
  removeDocumentLink: (
    documentId: string,
    recordType: BackendRecordLinkType,
    recordId: string,
  ) => Promise<void>;

  createDataSource: (payload: {
    sourceName: string;
    sourceType: string;
    linkedAccountId?: string | null;
  }) => Promise<DataSource>;
  updateDataSource: (
    id: string,
    patch: { sourceName?: string; sourceType?: string; linkedAccountId?: string | null },
  ) => Promise<void>;
  archiveDataSource: (id: string) => Promise<void>;

  // Isolated Demo-only AI Assistant local conversation state (never mixed with real DB)
  conversations: AssistantConversation[];
  createConversation: (title?: string) => AssistantConversation;
  renameConversation: (id: string, title: string) => void;
  deleteConversation: (id: string) => void;
  appendConversationMessages: (id: string, messages: AssistantMessage[]) => void;
}

const FinancialStoreContext = createContext<FinancialStoreContextValue | null>(null);

export function FinancialStoreProvider({ children }: { children: ReactNode }) {
  const { status: authStatus, user: authUser, refreshUser } = useAuth();
  const activeUserIdRef = useRef<string | null>(null);

  const [user, setUser] = useState<User>(EMPTY_USER);
  const [preferences, setPreferences] = useState<FinancialPreferences>(DEFAULT_PREFERENCES);
  const [financialYear, setFinancialYearState] = useState<FinancialYearId>('FY2026-27');

  const [isProfileLoading, setIsProfileLoading] = useState(false);
  const [profileError, setProfileError] = useState<string | null>(null);

  const [overviewLoading, setOverviewLoading] = useState(false);
  const [overviewError, setOverviewError] = useState<string | null>(null);
  const [overviewSummary, setOverviewSummary] = useState<OverviewSummaryResponse | null>(null);

  const [transactionsLoading, setTransactionsLoading] = useState(false);
  const [transactionsError, setTransactionsError] = useState<string | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [transactionsPagination, setTransactionsPagination] = useState({
    total: 0,
    page: 1,
    pageSize: 20,
    totalPages: 0,
  });

  const [cashflowLoading, setCashflowLoading] = useState(false);
  const [cashflowError, setCashflowError] = useState<string | null>(null);
  const [cashflowSummary, setCashflowSummary] = useState<CashflowSummaryResponse | null>(null);

  const [twinLoading, setTwinLoading] = useState(false);
  const [twinError, setTwinError] = useState<string | null>(null);
  const [twinState, setTwinState] = useState<FinancialTwinStateResponse | null>(null);
  const [netWorthHistory, setNetWorthHistory] = useState<NetWorthSnapshotItem[]>([]);
  const [netWorthMissingNote, setNetWorthMissingNote] = useState<string | null>(null);

  const [documentsLoading, setDocumentsLoading] = useState(false);
  const [documentsError, setDocumentsError] = useState<string | null>(null);
  const [documents, setDocuments] = useState<FinancialDocument[]>([]);

  const [sourcesLoading, setSourcesLoading] = useState(false);
  const [sourcesError, setSourcesError] = useState<string | null>(null);
  const [dataSources, setDataSources] = useState<DataSource[]>([]);
  const [importJobs, setImportJobs] = useState<ImportJob[]>([]);

  const [intelligenceLoading, setIntelligenceLoading] = useState(false);
  const [intelligenceError, setIntelligenceError] = useState<string | null>(null);
  const [forecastRuns, setForecastRuns] = useState<ForecastRunResponse[]>([]);
  const [taxAssessments, setTaxAssessments] = useState<TaxAssessmentResponse[]>([]);
  const [taxReserves, setTaxReserves] = useState<TaxReserveResponse[]>([]);
  const [persistedScenarios, setPersistedScenarios] = useState<FinancialScenarioResponse[]>([]);
  const [persistedActions, setPersistedActions] = useState<ActionPlanResponse[]>([]);
  const [persistedReports, setPersistedReports] = useState<FinancialReportResponse[]>([]);
  const [persistedContent, setPersistedContent] = useState<GeneratedContentResponse[]>([]);

  const [accounts, setAccounts] = useState<FinancialAccount[]>([]);
  const [categories, setCategories] = useState<CategoryResponse[]>([]);
  const [incomeSources, setIncomeSources] = useState<IncomeSource[]>([]);
  const [assetsLiabilities, setAssetsLiabilities] = useState<AssetLiabilityItem[]>([]);
  const [recurringCommitments, setRecurringCommitments] = useState<RecurringCommitment[]>([]);
  const [goals, setGoals] = useState<FinancialGoal[]>([]);

  // Isolated demo-only conversation list (kept separate from real DB records)
  const [conversations, setConversations] = useState<AssistantConversation[]>([]);

  const lastTxnParamsRef = useRef<TransactionListParams | undefined>(undefined);
  const lastOverviewPeriodRef = useRef<OverviewPeriod>('fy');
  const txnAbortRef = useRef<AbortController | null>(null);

  const clearAllFinancialState = useCallback(() => {
    setUser(EMPTY_USER);
    setPreferences(DEFAULT_PREFERENCES);
    setFinancialYearState('FY2026-27');
    setOverviewSummary(null);
    setOverviewError(null);
    setTransactions([]);
    setTransactionsPagination({ total: 0, page: 1, pageSize: 20, totalPages: 0 });
    setTransactionsError(null);
    setCashflowSummary(null);
    setCashflowError(null);
    setTwinState(null);
    setNetWorthHistory([]);
    setNetWorthMissingNote(null);
    setTwinError(null);
    setAccounts([]);
    setCategories([]);
    setIncomeSources([]);
    setAssetsLiabilities([]);
    setRecurringCommitments([]);
    setGoals([]);
    setDocuments([]);
    setDocumentsError(null);
    setDataSources([]);
    setImportJobs([]);
    setSourcesError(null);
    setForecastRuns([]);
    setTaxAssessments([]);
    setTaxReserves([]);
    setPersistedScenarios([]);
    setPersistedActions([]);
    setPersistedReports([]);
    setPersistedContent([]);
    setIntelligenceError(null);
    setConversations([]);
  }, []);

  // Load authenticated user profile & preferences on login / user switch
  useEffect(() => {
    if (authStatus !== 'authenticated' || !authUser) {
      if (activeUserIdRef.current !== null) {
        activeUserIdRef.current = null;
        clearAllFinancialState();
      }
      return;
    }

    if (activeUserIdRef.current && activeUserIdRef.current !== authUser.id) {
      clearAllFinancialState();
    }
    activeUserIdRef.current = authUser.id;

    let active = true;
    const controller = new AbortController();
    setIsProfileLoading(true);
    setProfileError(null);

    Promise.all([
      usersApi.getProfile(controller.signal),
      usersApi.getPreferences(controller.signal),
    ])
      .then(([profile, prefs]) => {
        if (!active) return;
        const mapped = mapUserProfileAndPreferences(profile, prefs);
        setUser(mapped.user);
        setPreferences(mapped.preferences);
        setFinancialYearState(mapped.preferences.preferredFinancialYear);
      })
      .catch((err) => {
        if (!active || controller.signal.aborted) return;
        setProfileError(formatApiErrorMessage(err, 'Unable to load user profile.'));
      })
      .finally(() => {
        if (active) setIsProfileLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [authStatus, authUser, clearAllFinancialState]);

  const syncAccountMap = useMemo(
    () => new Map(accounts.map((a) => [a.id, a])),
    [accounts],
  );
  const syncCategoryMap = useMemo(
    () => new Map(categories.map((c) => [c.id, c])),
    [categories],
  );

  const loadAccountsAndCategories = useCallback(async (signal?: AbortSignal) => {
    const [accRes, catList] = await Promise.all([
      accountsApi.list({ page: 1, page_size: 100 }, signal),
      categoriesApi.list(signal),
    ]);
    const mappedAccounts = (accRes.items ?? []).map(mapAccount);
    const safeCats = Array.isArray(catList) ? catList : [];
    setAccounts(mappedAccounts);
    setCategories(safeCats);
    return {
      mappedAccounts,
      accountMap: new Map(mappedAccounts.map((a) => [a.id, a])),
      categoryMap: new Map(safeCats.map((c) => [c.id, c])),
    };
  }, []);

  const loadTwinData = useCallback(async () => {
    if (authStatus !== 'authenticated') return;
    setTwinLoading(true);
    setTwinError(null);
    try {
      const [state, history] = await Promise.all([
        twinApi.getState(),
        twinApi.getNetWorthHistory(),
      ]);
      setTwinState(state);
      setNetWorthHistory(history.snapshots);
      setNetWorthMissingNote(history.missing_periods_note);

      const mappedAccounts = state.accounts.map(mapAccount);
      const accountMap = new Map(mappedAccounts.map((a) => [a.id, a]));
      setAccounts(mappedAccounts);

      const totalNetIncome = state.income_sources.reduce(
        (acc, src) => acc + decimalStringToMinor(src.expected_net_amount),
        0,
      );
      setIncomeSources(
        state.income_sources.map((src) => mapIncomeSource(src, accountMap, totalNetIncome)),
      );
      setRecurringCommitments(
        state.recurring_commitments.map((c) => mapCommitment(c, accountMap)),
      );
      setAssetsLiabilities([
        ...state.assets.map(mapAsset),
        ...state.liabilities.map(mapLiability),
      ]);
      setGoals(state.goals.map(mapGoal));
    } catch (err) {
      setTwinError(formatApiErrorMessage(err, 'Unable to load Financial Digital Twin state.'));
    } finally {
      setTwinLoading(false);
    }
  }, [authStatus]);

  const loadOverviewData = useCallback(
    async (period: OverviewPeriod) => {
      if (authStatus !== 'authenticated') return;
      lastOverviewPeriodRef.current = period;
      setOverviewLoading(true);
      setOverviewError(null);
      try {
        const range = getOverviewPeriodDateRange(financialYear, period);
        const fyRange = getFinancialYearDateRange(financialYear);
        const [summary, cashflow, twin, txns, catList] = await Promise.all([
          overviewApi.getSummary({ start_date: range.startDate, end_date: range.endDate }),
          cashflowApi.getSummary({ start_date: fyRange.startDate, end_date: fyRange.endDate }),
          twinApi.getState(),
          transactionsApi.list({ page: 1, page_size: 8, sort_by: 'transaction_date', sort_order: 'desc' }),
          categoriesApi.list(),
        ]);

        setOverviewSummary(summary);
        setCashflowSummary(cashflow);
        setTwinState(twin);

        const mappedAccounts = twin.accounts.map(mapAccount);
        const accountMap = new Map(mappedAccounts.map((a) => [a.id, a]));
        setAccounts(mappedAccounts);

        const safeCats = Array.isArray(catList) ? catList : [];
        setCategories(safeCats);
        const catMap = new Map(safeCats.map((c) => [c.id, c]));

        setTransactions(txns.items.map((t) => mapTransaction(t, accountMap, catMap)));
        setTransactionsPagination({
          total: txns.total,
          page: txns.page,
          pageSize: txns.page_size,
          totalPages: txns.total_pages,
        });

        const totalNetIncome = twin.income_sources.reduce(
          (acc, src) => acc + decimalStringToMinor(src.expected_net_amount),
          0,
        );
        setIncomeSources(
          twin.income_sources.map((src) => mapIncomeSource(src, accountMap, totalNetIncome)),
        );
        setRecurringCommitments(
          twin.recurring_commitments.map((c) => mapCommitment(c, accountMap)),
        );
        setAssetsLiabilities([
          ...twin.assets.map(mapAsset),
          ...twin.liabilities.map(mapLiability),
        ]);
        setGoals(twin.goals.map(mapGoal));
      } catch (err) {
        setOverviewError(formatApiErrorMessage(err, 'Unable to load financial overview.'));
      } finally {
        setOverviewLoading(false);
      }
    },
    [authStatus, financialYear],
  );

  const loadTransactionsData = useCallback(
    async (params?: TransactionListParams) => {
      if (authStatus !== 'authenticated') return;
      txnAbortRef.current?.abort();
      const controller = new AbortController();
      txnAbortRef.current = controller;

      const effectiveParams = params ?? lastTxnParamsRef.current ?? { page: 1, page_size: 20 };
      lastTxnParamsRef.current = effectiveParams;

      setTransactionsLoading(true);
      setTransactionsError(null);
      try {
        const [{ accountMap, categoryMap }, txnRes] = await Promise.all([
          loadAccountsAndCategories(controller.signal),
          transactionsApi.list(effectiveParams, controller.signal),
        ]);
        if (controller.signal.aborted) return;
        setTransactions(txnRes.items.map((t) => mapTransaction(t, accountMap, categoryMap)));
        setTransactionsPagination({
          total: txnRes.total,
          page: txnRes.page,
          pageSize: txnRes.page_size,
          totalPages: txnRes.total_pages,
        });
      } catch (err) {
        if (controller.signal.aborted) return;
        setTransactionsError(formatApiErrorMessage(err, 'Unable to load transactions.'));
      } finally {
        if (!controller.signal.aborted) {
          setTransactionsLoading(false);
        }
      }
    },
    [authStatus, loadAccountsAndCategories],
  );

  const loadCashflowData = useCallback(
    async (startDate?: string, endDate?: string) => {
      if (authStatus !== 'authenticated') return;
      setCashflowLoading(true);
      setCashflowError(null);
      try {
        const fyRange = getFinancialYearDateRange(financialYear);
        const start = startDate ?? fyRange.startDate;
        const end = endDate ?? fyRange.endDate;
        const [{ accountMap }, cf, incRes, comRes] = await Promise.all([
          loadAccountsAndCategories(),
          cashflowApi.getSummary({ start_date: start, end_date: end }),
          incomeApi.list({ page: 1, page_size: 100 }),
          commitmentsApi.list({ page: 1, page_size: 100 }),
        ]);
        setCashflowSummary(cf);
        const totalNet = incRes.items.reduce(
          (acc, src) => acc + decimalStringToMinor(src.expected_net_amount),
          0,
        );
        setIncomeSources(incRes.items.map((src) => mapIncomeSource(src, accountMap, totalNet)));
        setRecurringCommitments(comRes.items.map((c) => mapCommitment(c, accountMap)));
      } catch (err) {
        setCashflowError(formatApiErrorMessage(err, 'Unable to load cashflow analytics.'));
      } finally {
        setCashflowLoading(false);
      }
    },
    [authStatus, financialYear, loadAccountsAndCategories],
  );

  const loadDocumentsData = useCallback(async () => {
    if (authStatus !== 'authenticated') return;
    setDocumentsLoading(true);
    setDocumentsError(null);
    try {
      const res = await documentsApi.list({ page: 1, page_size: 100 });
      setDocuments(res.items.map(mapDocument));
    } catch (err) {
      setDocumentsError(formatApiErrorMessage(err, 'Unable to load documents.'));
    } finally {
      setDocumentsLoading(false);
    }
  }, [authStatus]);

  const loadSourcesData = useCallback(async () => {
    if (authStatus !== 'authenticated') return;
    setSourcesLoading(true);
    setSourcesError(null);
    try {
      const [srcRes, impRes] = await Promise.all([
        sourcesApi.list({ page: 1, page_size: 100 }),
        sourcesApi.listImports({ page: 1, page_size: 100 }),
      ]);
      setDataSources(srcRes.items.map(mapDataSource));
      setImportJobs(impRes.items.map(mapImportBatch));
    } catch (err) {
      setSourcesError(formatApiErrorMessage(err, 'Unable to load data sources.'));
    } finally {
      setSourcesLoading(false);
    }
  }, [authStatus]);

  const loadImportRecords = useCallback(async (importId: string) => {
    return sourcesApi.listImportRecords(importId, { page: 1, page_size: 50 });
  }, []);

  const loadIntelligenceData = useCallback(async () => {
    if (authStatus !== 'authenticated') return;
    setIntelligenceLoading(true);
    setIntelligenceError(null);
    try {
      const [forecasts, assessments, reserves, scenariosRes, actionsRes, reportsRes, contentRes] =
        await Promise.all([
          intelligenceApi.listForecasts({ page: 1, page_size: 20 }),
          intelligenceApi.listTaxAssessments({ page: 1, page_size: 20 }),
          intelligenceApi.listTaxReserves({ page: 1, page_size: 20 }),
          intelligenceApi.listScenarios({ page: 1, page_size: 20 }),
          intelligenceApi.listActions({ page: 1, page_size: 20 }),
          intelligenceApi.listReports({ page: 1, page_size: 20 }),
          intelligenceApi.listContent({ page: 1, page_size: 20 }),
        ]);
      setForecastRuns(forecasts.items);
      setTaxAssessments(assessments.items);
      setTaxReserves(reserves.items);
      setPersistedScenarios(scenariosRes.items);
      setPersistedActions(actionsRes.items);
      setPersistedReports(reportsRes.items);
      setPersistedContent(contentRes.items);
    } catch (err) {
      setIntelligenceError(
        formatApiErrorMessage(err, 'Unable to load persisted intelligence records.'),
      );
    } finally {
      setIntelligenceLoading(false);
    }
  }, [authStatus]);

  const generateReport = useCallback(async (payload: GenerateReportRequest) => {
    const report = await genaiApi.generateReport(payload);
    setPersistedReports((prev) => [report, ...prev.filter((item) => item.id !== report.id)]);
    return report;
  }, []);

  const invalidateAfterTransactionMutation = useCallback(async () => {
    void loadTransactionsData(lastTxnParamsRef.current);
    void loadTwinData();
    if (overviewSummary) {
      void loadOverviewData(lastOverviewPeriodRef.current);
    }
  }, [loadOverviewData, loadTransactionsData, loadTwinData, overviewSummary]);

  const twinPosition = useMemo<TwinPositionSummary>(() => {
    if (twinState) {
      return {
        totalAssetsMinor: decimalStringToMinor(twinState.recorded_total_assets),
        totalLiabilitiesMinor: decimalStringToMinor(twinState.recorded_total_liabilities),
        availableCashMinor: decimalStringToMinor(twinState.available_cash),
        reservedCashMinor: decimalStringToMinor(twinState.reserved_cash),
        netWorthMinor: decimalStringToMinor(twinState.recorded_net_worth),
      };
    }
    return {
      totalAssetsMinor: 0,
      totalLiabilitiesMinor: 0,
      availableCashMinor: 0,
      reservedCashMinor: 0,
      netWorthMinor: 0,
    };
  }, [twinState]);

  const setFinancialYear = useCallback(
    (fy: FinancialYearId) => {
      setFinancialYearState(fy);
      setPreferences((prev) => ({ ...prev, preferredFinancialYear: fy }));
      if (authStatus === 'authenticated') {
        void usersApi.updatePreferences({ preferred_financial_year: fy }).catch(() => undefined);
      }
    },
    [authStatus],
  );

  const updateUser = useCallback(
    async (patch: Partial<Omit<User, 'id'>>) => {
      const updated = await usersApi.updateProfile({
        full_name: patch.name,
        date_of_birth: patch.dateOfBirth ?? undefined,
        employment_type: patch.employmentType
          ? mapEmploymentTypeToBackend(patch.employmentType)
          : undefined,
        tax_residence: patch.taxResidencyStatus,
      });
      setUser((prev) => ({
        ...prev,
        name: updated.full_name,
        preferredName: updated.full_name.split(' ')[0] || updated.full_name,
        dateOfBirth: updated.date_of_birth ?? undefined,
        taxResidencyStatus: updated.tax_residence,
        lastDataSyncAt: updated.updated_at,
      }));
      await refreshUser();
    },
    [refreshUser],
  );

  const updatePreferences = useCallback(async (patch: Partial<FinancialPreferences>) => {
    const nextMerged = { ...preferences, ...patch };
    const updated = await usersApi.updatePreferences({
      preferred_financial_year: patch.preferredFinancialYear,
      currency: patch.displayCurrency,
      minimum_cash_reserve:
        patch.minCashReserveMinor !== undefined
          ? minorToDecimalString(patch.minCashReserveMinor)
          : undefined,
      emergency_fund_months:
        patch.emergencyFundTargetMinor !== undefined
          ? Math.max(1, Math.min(60, Math.round(patch.emergencyFundTargetMinor / 5000000)))
          : undefined,
      ai_context_enabled: patch.aiGroundingEnabled,
      notification_preferences: {
        planning_style: nextMerged.planningStyle,
        obligation_alerts_enabled: nextMerged.obligationAlertsEnabled,
        emergency_fund_target_minor: nextMerged.emergencyFundTargetMinor,
      },
    });
    const mapped = mapUserProfileAndPreferences(
      {
        id: user.id,
        full_name: user.name,
        email: user.email,
        date_of_birth: user.dateOfBirth ?? null,
        employment_type: mapEmploymentTypeToBackend(user.employmentType),
        tax_residence: user.taxResidencyStatus ?? 'India',
        is_active: true,
        created_at: user.lastDataSyncAt || new Date().toISOString(),
        updated_at: updated.updated_at,
      },
      updated,
    );
    setPreferences(mapped.preferences);
    setFinancialYearState(mapped.preferences.preferredFinancialYear);
  }, [preferences, user]);

  const addTransaction = useCallback(
    async (
      txn: Omit<Transaction, 'id' | 'provenance' | 'sourceKind'> & {
        categoryId?: string | null;
        idempotencyKey?: string;
      },
    ) => {
      const direction: 'credit' | 'debit' =
        txn.transactionType === 'income' || txn.amountMinor >= 0 ? 'credit' : 'debit';
      const backendType = mapFrontendTxnTypeToBackend(txn.transactionType, direction);
      const matchedCat =
        txn.categoryId ??
        categories.find((c) => c.name.toLowerCase() === txn.category.toLowerCase())?.id ??
        null;
      const key =
        txn.idempotencyKey ||
        (typeof crypto !== 'undefined' && crypto.randomUUID
          ? crypto.randomUUID()
          : `txn_${Date.now()}`);

      const created = await transactionsApi.create(
        {
          account_id: txn.accountId,
          category_id: matchedCat,
          transaction_date: txn.date,
          description: txn.description,
          amount: minorToDecimalString(Math.abs(txn.amountMinor)),
          direction,
          transaction_type: backendType,
          principal_amount: txn.principalMinor
            ? minorToDecimalString(txn.principalMinor)
            : undefined,
          interest_amount: txn.interestMinor
            ? minorToDecimalString(txn.interestMinor)
            : undefined,
          notes: txn.notes ?? null,
        },
        key,
      );
      await invalidateAfterTransactionMutation();
      return mapTransaction(created, syncAccountMap, syncCategoryMap);
    },
    [categories, invalidateAfterTransactionMutation, syncAccountMap, syncCategoryMap],
  );

  const createTransfer = useCallback(
    async (payload: {
      sourceAccountId: string;
      destinationAccountId: string;
      transferDate: string;
      amountMinor: number;
      description?: string;
      notes?: string;
      idempotencyKey?: string;
    }) => {
      const key =
        payload.idempotencyKey ||
        (typeof crypto !== 'undefined' && crypto.randomUUID
          ? crypto.randomUUID()
          : `xfer_${Date.now()}`);
      await transactionsApi.createTransfer(
        {
          source_account_id: payload.sourceAccountId,
          destination_account_id: payload.destinationAccountId,
          transfer_date: payload.transferDate,
          amount: minorToDecimalString(Math.abs(payload.amountMinor)),
          description: payload.description || 'Internal Account Transfer',
          notes: payload.notes ?? null,
        },
        key,
      );
      await invalidateAfterTransactionMutation();
    },
    [invalidateAfterTransactionMutation],
  );

  const updateTransaction = useCallback(
    async (
      id: string,
      patch: Partial<Omit<Transaction, 'id'>> & { categoryId?: string | null },
    ) => {
      const matchedCat =
        patch.categoryId !== undefined
          ? patch.categoryId
          : patch.category
            ? categories.find((c) => c.name.toLowerCase() === patch.category?.toLowerCase())?.id
            : undefined;
      const prevTransactions = transactions;
      if (patch.category || patch.reviewStatus || patch.description !== undefined || patch.date !== undefined || patch.amountMinor !== undefined || patch.notes !== undefined) {
        setTransactions((prev) =>
          prev.map((t) =>
            t.id === id
              ? {
                  ...t,
                  ...(patch.category !== undefined ? { category: patch.category } : {}),
                  ...(patch.reviewStatus !== undefined ? { reviewStatus: patch.reviewStatus } : {}),
                  ...(patch.description !== undefined ? { description: patch.description } : {}),
                  ...(patch.date !== undefined ? { date: patch.date } : {}),
                  ...(patch.amountMinor !== undefined ? { amountMinor: patch.amountMinor } : {}),
                  ...(patch.notes !== undefined ? { notes: patch.notes } : {}),
                }
              : t,
          ),
        );
      }
      try {
        await transactionsApi.update(id, {
          category_id: matchedCat,
          transaction_date: patch.date,
          description: patch.description,
          amount:
            patch.amountMinor !== undefined
              ? minorToDecimalString(Math.abs(patch.amountMinor))
              : undefined,
          verification_status: patch.reviewStatus,
          notes: patch.notes,
        });
      } catch (err) {
        setTransactions(prevTransactions);
        throw err;
      }
      // Refresh derived summaries in the background without blocking the UI.
      void loadTwinData();
      if (overviewSummary) {
        void loadOverviewData(lastOverviewPeriodRef.current);
      }
    },
    [categories, loadOverviewData, loadTwinData, overviewSummary, transactions],
  );

  const archiveTransaction = useCallback(
    async (id: string) => {
      await transactionsApi.archive(id);
      await invalidateAfterTransactionMutation();
    },
    [invalidateAfterTransactionMutation],
  );

  const bulkUpdateTransactions = useCallback(
    async (ids: string[], categoryId: string, reviewStatus?: ReviewStatus) => {
      await Promise.all(
        ids.map((id) =>
          transactionsApi.update(id, {
            category_id: categoryId,
            ...(reviewStatus ? { verification_status: reviewStatus } : {}),
          }),
        ),
      );
      await invalidateAfterTransactionMutation();
    },
    [invalidateAfterTransactionMutation],
  );

  const addIncomeSource = useCallback(
    async (source: Omit<IncomeSource, 'id' | 'sharePercent' | 'provenance' | 'active'>) => {
      const freqMap: Record<IncomeSource['paymentFrequency'], 'monthly' | 'quarterly' | 'irregular' | 'annual'> = {
        Monthly: 'monthly',
        Quarterly: 'quarterly',
        Irregular: 'irregular',
        Annual: 'annual',
      };
      const created = await incomeApi.create({
        account_id: source.receivingAccountId ?? null,
        source_name: source.name,
        income_type: source.type,
        expected_gross_amount: minorToDecimalString(source.grossAmountMinor),
        expected_net_amount: minorToDecimalString(source.netExpectedMinor),
        expected_tds: minorToDecimalString(source.tdsMinor),
        payment_frequency: freqMap[source.paymentFrequency],
      });
      await Promise.allSettled([loadCashflowData(), loadTwinData()]);
      return mapIncomeSource(created, syncAccountMap, source.netExpectedMinor);
    },
    [loadCashflowData, loadTwinData, syncAccountMap],
  );

  const updateIncomeSource = useCallback(
    async (id: string, patch: Partial<Omit<IncomeSource, 'id'>>) => {
      const freqMap: Record<IncomeSource['paymentFrequency'], 'monthly' | 'quarterly' | 'irregular' | 'annual'> = {
        Monthly: 'monthly',
        Quarterly: 'quarterly',
        Irregular: 'irregular',
        Annual: 'annual',
      };
      await incomeApi.update(id, {
        source_name: patch.name,
        income_type: patch.type,
        expected_gross_amount:
          patch.grossAmountMinor !== undefined
            ? minorToDecimalString(patch.grossAmountMinor)
            : undefined,
        expected_net_amount:
          patch.netExpectedMinor !== undefined
            ? minorToDecimalString(patch.netExpectedMinor)
            : undefined,
        expected_tds:
          patch.tdsMinor !== undefined ? minorToDecimalString(patch.tdsMinor) : undefined,
        payment_frequency: patch.paymentFrequency ? freqMap[patch.paymentFrequency] : undefined,
        status: patch.active !== undefined ? (patch.active ? 'active' : 'inactive') : undefined,
      });
      await Promise.allSettled([loadCashflowData(), loadTwinData()]);
    },
    [loadCashflowData, loadTwinData],
  );

  const archiveIncomeSource = useCallback(
    async (id: string) => {
      await incomeApi.archive(id);
      await Promise.allSettled([loadCashflowData(), loadTwinData()]);
    },
    [loadCashflowData, loadTwinData],
  );

  const addCommitment = useCallback(
    async (item: Omit<RecurringCommitment, 'id' | 'provenance' | 'active'>) => {
      const freqMap: Record<RecurringCommitment['cadence'], 'monthly' | 'quarterly' | 'annual'> = {
        Monthly: 'monthly',
        Quarterly: 'quarterly',
        Annual: 'annual',
      };
      const created = await commitmentsApi.create({
        account_id: item.accountId ?? null,
        commitment_name: item.title,
        commitment_type: item.category.toLowerCase(),
        amount: minorToDecimalString(item.amountMinor),
        frequency: freqMap[item.cadence],
        next_due_date: item.nextDueDate,
        is_mandatory: item.essential,
      });
      await Promise.allSettled([loadCashflowData(), loadTwinData()]);
      return mapCommitment(created, syncAccountMap);
    },
    [loadCashflowData, loadTwinData, syncAccountMap],
  );

  const updateCommitment = useCallback(
    async (id: string, patch: Partial<Omit<RecurringCommitment, 'id'>>) => {
      const freqMap: Record<RecurringCommitment['cadence'], 'monthly' | 'quarterly' | 'annual'> = {
        Monthly: 'monthly',
        Quarterly: 'quarterly',
        Annual: 'annual',
      };
      await commitmentsApi.update(id, {
        commitment_name: patch.title,
        commitment_type: patch.category?.toLowerCase(),
        amount: patch.amountMinor !== undefined ? minorToDecimalString(patch.amountMinor) : undefined,
        frequency: patch.cadence ? freqMap[patch.cadence] : undefined,
        next_due_date: patch.nextDueDate,
        is_mandatory: patch.essential,
        status: patch.active !== undefined ? (patch.active ? 'active' : 'paused') : undefined,
      });
      await Promise.allSettled([loadCashflowData(), loadTwinData()]);
    },
    [loadCashflowData, loadTwinData],
  );

  const archiveCommitment = useCallback(
    async (id: string) => {
      await commitmentsApi.archive(id);
      await Promise.allSettled([loadCashflowData(), loadTwinData()]);
    },
    [loadCashflowData, loadTwinData],
  );

  const addAccount = useCallback(
    async (account: Omit<FinancialAccount, 'id' | 'lastSyncedAt' | 'provenance'>) => {
      const created = await accountsApi.create({
        account_name: account.name,
        institution_name: account.institution,
        account_type: account.accountType as BackendAccountType,
        masked_account_number: account.maskedNumber,
        currency: account.currency,
        opening_balance: minorToDecimalString(account.balanceMinor),
        opening_balance_date: account.balanceDate,
      });
      const mapped = mapAccount(created);
      setAccounts((prev) => [mapped, ...prev]);
      void loadTwinData();
      return mapped;
    },
    [loadTwinData],
  );

  const updateAccount = useCallback(
    async (id: string, patch: Partial<Omit<FinancialAccount, 'id'>>) => {
      const updated = await accountsApi.update(id, {
        account_name: patch.name,
        institution_name: patch.institution,
        account_type: patch.accountType as BackendAccountType | undefined,
        masked_account_number: patch.maskedNumber,
      });
      const mapped = mapAccount(updated);
      setAccounts((prev) => prev.map((a) => (a.id === id ? mapped : a)));
      void loadTwinData();
    },
    [loadTwinData],
  );

  const recordAccountBalance = useCallback(
    async (accountId: string, balanceMinor: number, balanceDate: string) => {
      await accountsApi.recordBalance(accountId, {
        balance: minorToDecimalString(balanceMinor),
        balance_date: balanceDate,
      });
      void loadTwinData();
    },
    [loadTwinData],
  );

  const archiveAccount = useCallback(
    async (id: string) => {
      await accountsApi.archive(id);
      setAccounts((prev) => prev.filter((a) => a.id !== id));
      void loadTwinData();
    },
    [loadTwinData],
  );

  const addAssetOrLiability = useCallback(
    async (item: Omit<AssetLiabilityItem, 'id' | 'provenance'>) => {
      if (item.kind === 'asset') {
        const created = await assetsApi.create({
          asset_name: item.name,
          asset_type: item.category,
          acquisition_value: minorToDecimalString(item.amountMinor),
          acquisition_date: item.valuationDate,
          ownership_percentage: String(item.ownershipPercent ?? 100),
          initial_estimated_value: minorToDecimalString(item.amountMinor),
          initial_valuation_date: item.valuationDate,
        });
        const mapped = mapAsset(created);
        setAssetsLiabilities((prev) => [mapped, ...prev]);
        void loadTwinData();
        return mapped;
      }
      const created = await liabilitiesApi.create({
        liability_name: item.name,
        liability_type: item.category,
        lender: item.lender || 'Lender',
        original_principal: minorToDecimalString(item.amountMinor),
        interest_rate: String(item.interestRatePercent ?? 0),
        emi_amount: item.emiMinor ? minorToDecimalString(item.emiMinor) : undefined,
        initial_outstanding_principal: minorToDecimalString(item.amountMinor),
        initial_balance_date: item.valuationDate,
      });
      const mapped = mapLiability(created);
      setAssetsLiabilities((prev) => [mapped, ...prev]);
      void loadTwinData();
      return mapped;
    },
    [loadTwinData],
  );

  const updateAssetOrLiability = useCallback(
    async (
      id: string,
      kind: 'asset' | 'liability',
      patch: Partial<Omit<AssetLiabilityItem, 'id' | 'kind'>>,
    ) => {
      if (kind === 'asset') {
        const updated = await assetsApi.update(id, {
          asset_name: patch.name,
          asset_type: patch.category,
          ownership_percentage:
            patch.ownershipPercent !== undefined ? String(patch.ownershipPercent) : undefined,
        });
        const mapped = mapAsset(updated);
        setAssetsLiabilities((prev) => prev.map((x) => (x.id === id ? mapped : x)));
      } else {
        const updated = await liabilitiesApi.update(id, {
          liability_name: patch.name,
          liability_type: patch.category,
          lender: patch.lender,
          interest_rate:
            patch.interestRatePercent !== undefined ? String(patch.interestRatePercent) : undefined,
          emi_amount: patch.emiMinor !== undefined ? minorToDecimalString(patch.emiMinor) : undefined,
        });
        const mapped = mapLiability(updated);
        setAssetsLiabilities((prev) => prev.map((x) => (x.id === id ? mapped : x)));
      }
      void loadTwinData();
    },
    [loadTwinData],
  );

  const recordAssetValuation = useCallback(
    async (assetId: string, estimatedMinor: number, valuationDate: string) => {
      await assetsApi.addValuation(assetId, {
        estimated_value: minorToDecimalString(estimatedMinor),
        valuation_date: valuationDate,
      });
      void loadTwinData();
    },
    [loadTwinData],
  );

  const recordLiabilityBalance = useCallback(
    async (liabilityId: string, outstandingMinor: number, balanceDate: string) => {
      await liabilitiesApi.addBalance(liabilityId, {
        outstanding_principal: minorToDecimalString(outstandingMinor),
        balance_date: balanceDate,
      });
      void loadTwinData();
    },
    [loadTwinData],
  );

  const archiveAssetOrLiability = useCallback(
    async (id: string, kind: 'asset' | 'liability') => {
      if (kind === 'asset') {
        await assetsApi.archive(id);
      } else {
        await liabilitiesApi.archive(id);
      }
      setAssetsLiabilities((prev) => prev.filter((x) => x.id !== id));
      void loadTwinData();
    },
    [loadTwinData],
  );

  const addGoal = useCallback(
    async (goal: Omit<FinancialGoal, 'id' | 'statusLabel'>) => {
      const created = await goalsApi.create({
        goal_name: goal.title,
        target_amount: minorToDecimalString(goal.targetAmountMinor),
        target_date: goal.targetDate,
        priority: goal.priority === 'High' ? 'high' : 'medium',
      });
      const mapped = mapGoal(created);
      setGoals((prev) => [mapped, ...prev]);
      void loadTwinData();
      return mapped;
    },
    [loadTwinData],
  );

  const updateGoal = useCallback(
    async (id: string, patch: Partial<Omit<FinancialGoal, 'id'>>) => {
      const updated = await goalsApi.update(id, {
        goal_name: patch.title,
        target_amount:
          patch.targetAmountMinor !== undefined
            ? minorToDecimalString(patch.targetAmountMinor)
            : undefined,
        target_date: patch.targetDate,
        priority: patch.priority ? (patch.priority === 'High' ? 'high' : 'medium') : undefined,
      });
      const mapped = mapGoal(updated);
      setGoals((prev) => prev.map((g) => (g.id === id ? mapped : g)));
      void loadTwinData();
    },
    [loadTwinData],
  );

  const allocateGoalFunds = useCallback(
    async (goalId: string, accountId: string, amountMinor: number, allocationDate: string) => {
      await goalsApi.allocate(goalId, {
        account_id: accountId,
        allocated_amount: minorToDecimalString(amountMinor),
        allocation_date: allocationDate,
      });
      void loadTwinData();
    },
    [loadTwinData],
  );

  const archiveGoal = useCallback(
    async (id: string) => {
      await goalsApi.archive(id);
      setGoals((prev) => prev.filter((g) => g.id !== id));
      void loadTwinData();
    },
    [loadTwinData],
  );

  const updateDocument = useCallback(
    async (
      id: string,
      patch: {
        originalFilename?: string;
        documentType?: DocumentCategory;
        verificationStatus?: ReviewStatus;
      },
    ) => {
      const prevDocuments = documents;
      setDocuments((prev) =>
        prev.map((d) =>
          d.id === id
            ? {
                ...d,
                ...(patch.originalFilename !== undefined ? { title: patch.originalFilename } : {}),
                ...(patch.documentType !== undefined ? { category: patch.documentType } : {}),
                ...(patch.verificationStatus !== undefined ? { status: patch.verificationStatus } : {}),
              }
            : d,
        ),
      );
      try {
        await documentsApi.update(id, {
          original_filename: patch.originalFilename,
          document_type: patch.documentType,
          verification_status: patch.verificationStatus,
        });
      } catch (err) {
        setDocuments(prevDocuments);
        throw err;
      }
    },
    [documents],
  );

  const archiveDocument = useCallback(
    async (id: string) => {
      await documentsApi.archive(id);
      await loadDocumentsData();
    },
    [loadDocumentsData],
  );

  const createDocumentLink = useCallback(
    async (documentId: string, recordType: BackendRecordLinkType, recordId: string) => {
      await documentsApi.createLink(documentId, {
        record_type: recordType,
        record_id: recordId,
      });
      await loadDocumentsData();
    },
    [loadDocumentsData],
  );

  const removeDocumentLink = useCallback(
    async (documentId: string, recordType: BackendRecordLinkType, recordId: string) => {
      await documentsApi.removeLink(documentId, recordType, recordId);
      await loadDocumentsData();
    },
    [loadDocumentsData],
  );

  const createDataSource = useCallback(
    async (payload: {
      sourceName: string;
      sourceType: string;
      linkedAccountId?: string | null;
    }) => {
      const created = await sourcesApi.create({
        source_name: payload.sourceName,
        source_type: payload.sourceType,
        linked_account_id: payload.linkedAccountId ?? null,
      });
      await loadSourcesData();
      return mapDataSource(created);
    },
    [loadSourcesData],
  );

  const updateDataSource = useCallback(
    async (
      id: string,
      patch: { sourceName?: string; sourceType?: string; linkedAccountId?: string | null },
    ) => {
      await sourcesApi.update(id, {
        source_name: patch.sourceName,
        source_type: patch.sourceType,
        linked_account_id: patch.linkedAccountId,
      });
      await loadSourcesData();
    },
    [loadSourcesData],
  );

  const archiveDataSource = useCallback(
    async (id: string) => {
      await sourcesApi.archive(id);
      await loadSourcesData();
    },
    [loadSourcesData],
  );

  const createConversation = useCallback((title?: string): AssistantConversation => {
    const conv: AssistantConversation = {
      id: `demo_conv_${Date.now()}`,
      title: title || 'Demo Conversation',
      updatedAt: new Date().toISOString(),
      messages: [],
    };
    setConversations((prev) => [conv, ...prev]);
    return conv;
  }, []);

  const renameConversation = useCallback((id: string, title: string) => {
    setConversations((prev) =>
      prev.map((c) => (c.id === id ? { ...c, title, updatedAt: new Date().toISOString() } : c)),
    );
  }, []);

  const deleteConversation = useCallback((id: string) => {
    setConversations((prev) => prev.filter((c) => c.id !== id));
  }, []);

  const appendConversationMessages = useCallback((id: string, messages: AssistantMessage[]) => {
    setConversations((prev) =>
      prev.map((c) =>
        c.id === id
          ? { ...c, updatedAt: new Date().toISOString(), messages: [...c.messages, ...messages] }
          : c,
      ),
    );
  }, []);

  const value = useMemo<FinancialStoreContextValue>(
    () => ({
      user,
      preferences,
      financialYear,
      setFinancialYear,
      isProfileLoading,
      profileError,
      overviewLoading,
      overviewError,
      transactionsLoading,
      transactionsError,
      cashflowLoading,
      cashflowError,
      twinLoading,
      twinError,
      documentsLoading,
      documentsError,
      sourcesLoading,
      sourcesError,
      intelligenceLoading,
      intelligenceError,
      accounts,
      categories,
      transactions,
      transactionsPagination,
      incomeSources,
      assetsLiabilities,
      recurringCommitments,
      goals,
      documents,
      dataSources,
      importJobs,
      overviewSummary,
      cashflowSummary,
      twinState,
      netWorthHistory,
      netWorthMissingNote,
      twinPosition,
      forecastRuns,
      taxAssessments,
      taxReserves,
      persistedScenarios,
      persistedActions,
      persistedReports,
      persistedContent,
      loadOverviewData,
      loadTransactionsData,
      loadCashflowData,
      loadTwinData,
      loadDocumentsData,
      loadSourcesData,
      loadImportRecords,
      loadIntelligenceData,
      generateReport,
      updateUser,
      updatePreferences,
      addTransaction,
      createTransfer,
      updateTransaction,
      archiveTransaction,
      bulkUpdateTransactions,
      addIncomeSource,
      updateIncomeSource,
      archiveIncomeSource,
      addCommitment,
      updateCommitment,
      archiveCommitment,
      addAccount,
      updateAccount,
      recordAccountBalance,
      archiveAccount,
      addAssetOrLiability,
      updateAssetOrLiability,
      recordAssetValuation,
      recordLiabilityBalance,
      archiveAssetOrLiability,
      addGoal,
      updateGoal,
      allocateGoalFunds,
      archiveGoal,
      updateDocument,
      archiveDocument,
      createDocumentLink,
      removeDocumentLink,
      createDataSource,
      updateDataSource,
      archiveDataSource,
      conversations,
      createConversation,
      renameConversation,
      deleteConversation,
      appendConversationMessages,
    }),
    [
      user,
      preferences,
      financialYear,
      setFinancialYear,
      isProfileLoading,
      profileError,
      overviewLoading,
      overviewError,
      transactionsLoading,
      transactionsError,
      cashflowLoading,
      cashflowError,
      twinLoading,
      twinError,
      documentsLoading,
      documentsError,
      sourcesLoading,
      sourcesError,
      intelligenceLoading,
      intelligenceError,
      accounts,
      categories,
      transactions,
      transactionsPagination,
      incomeSources,
      assetsLiabilities,
      recurringCommitments,
      goals,
      documents,
      dataSources,
      importJobs,
      overviewSummary,
      cashflowSummary,
      twinState,
      netWorthHistory,
      netWorthMissingNote,
      twinPosition,
      forecastRuns,
      taxAssessments,
      taxReserves,
      persistedScenarios,
      persistedActions,
      persistedReports,
      persistedContent,
      loadOverviewData,
      loadTransactionsData,
      loadCashflowData,
      loadTwinData,
      loadDocumentsData,
      loadSourcesData,
      loadImportRecords,
      loadIntelligenceData,
      generateReport,
      updateUser,
      updatePreferences,
      addTransaction,
      createTransfer,
      updateTransaction,
      archiveTransaction,
      bulkUpdateTransactions,
      addIncomeSource,
      updateIncomeSource,
      archiveIncomeSource,
      addCommitment,
      updateCommitment,
      archiveCommitment,
      addAccount,
      updateAccount,
      recordAccountBalance,
      archiveAccount,
      addAssetOrLiability,
      updateAssetOrLiability,
      recordAssetValuation,
      recordLiabilityBalance,
      archiveAssetOrLiability,
      addGoal,
      updateGoal,
      allocateGoalFunds,
      archiveGoal,
      updateDocument,
      archiveDocument,
      createDocumentLink,
      removeDocumentLink,
      createDataSource,
      updateDataSource,
      archiveDataSource,
      conversations,
      createConversation,
      renameConversation,
      deleteConversation,
      appendConversationMessages,
    ],
  );

  return (
    <FinancialStoreContext.Provider value={value}>{children}</FinancialStoreContext.Provider>
  );
}

export function useFinancialStore() {
  const ctx = useContext(FinancialStoreContext);
  if (!ctx) {
    throw new Error('useFinancialStore must be used inside FinancialStoreProvider');
  }
  return ctx;
}
