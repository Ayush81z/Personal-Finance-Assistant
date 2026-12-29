import type {
  AccountResponse,
  AssetResponse,
  CategoryResponse,
  CommitmentResponse,
  DataSourceResponse,
  DocumentResponse,
  GoalResponse,
  ImportBatchResponse,
  IncomeSourceResponse,
  LiabilityResponse,
  TransactionResponse,
  UserPreferenceResponse,
  UserProfileResponse,
} from '@/api/types';
import type {
  AssetLiabilityItem,
  CurrencyCode,
  DocumentCategory,
  FinancialAccount,
  FinancialDocument,
  FinancialGoal,
  FinancialPreferences,
  FinancialYearId,
  ImportJob,
  IncomeSource,
  DataSource,
  RecordProvenance,
  RecurringCommitment,
  ReviewStatus,
  Transaction,
  TransactionType,
  User,
} from '@/types/financial';

/**
 * Converts a backend decimal string (e.g. "165000.50") to integer minor units (16500050)
 * using exact string arithmetic rather than floating-point multiplication.
 */
export function decimalStringToMinor(value: string | null | undefined): number {
  if (value === null || value === undefined) return 0;
  const trimmed = String(value).trim();
  if (!trimmed) return 0;
  const negative = trimmed.startsWith('-');
  const unsigned = negative || trimmed.startsWith('+') ? trimmed.slice(1) : trimmed;
  const [wholePart = '0', fracPartRaw = ''] = unsigned.split('.');
  const wholeDigits = wholePart.replace(/\D/g, '') || '0';
  const fracDigits = fracPartRaw.replace(/\D/g, '').padEnd(2, '0').slice(0, 2);
  const minor = Number.parseInt(wholeDigits, 10) * 100 + Number.parseInt(fracDigits, 10);
  return negative ? -minor : minor;
}

export function decimalStringToMinorOrNull(value: string | null | undefined): number | null {
  if (value === null || value === undefined || value === '') return null;
  return decimalStringToMinor(value);
}

/**
 * Converts integer minor units (e.g. 16500050) to a fixed 2-decimal string ("165000.50").
 */
export function minorToDecimalString(minor: number): string {
  const rounded = Math.trunc(minor);
  const negative = rounded < 0;
  const abs = Math.abs(rounded);
  const whole = Math.floor(abs / 100);
  const frac = String(abs % 100).padStart(2, '0');
  return `${negative ? '-' : ''}${whole}.${frac}`;
}

export function mapEmploymentTypeFromBackend(value: string): User['employmentType'] {
  switch (value) {
    case 'salaried':
      return 'Salaried';
    case 'self_employed':
      return 'Self-Employed';
    case 'freelance':
      return 'Freelance';
    case 'business_owner':
      return 'Business Owner';
    case 'salaried_and_freelance':
    default:
      return 'Salaried + Freelance';
  }
}

export function mapEmploymentTypeToBackend(
  value: User['employmentType'],
): 'salaried' | 'self_employed' | 'freelance' | 'business_owner' | 'salaried_and_freelance' {
  switch (value) {
    case 'Salaried':
      return 'salaried';
    case 'Self-Employed':
      return 'self_employed';
    case 'Freelance':
      return 'freelance';
    case 'Business Owner':
      return 'business_owner';
    case 'Salaried + Freelance':
    default:
      return 'salaried_and_freelance';
  }
}

export function mapUserProfileAndPreferences(
  profile: UserProfileResponse,
  prefs: UserPreferenceResponse,
): { user: User; preferences: FinancialPreferences } {
  const notif = prefs.notification_preferences || {};
  const planningStyleRaw = notif.planning_style;
  const planningStyle: FinancialPreferences['planningStyle'] =
    planningStyleRaw === 'conservative' ||
    planningStyleRaw === 'balanced' ||
    planningStyleRaw === 'growth_oriented'
      ? planningStyleRaw
      : 'balanced';

  const currency = (
    prefs.currency === 'INR' || prefs.currency === 'USD' || prefs.currency === 'EUR'
      ? prefs.currency
      : 'INR'
  ) as CurrencyCode;

  const financialYear = (
    prefs.preferred_financial_year === 'FY2025-26' || prefs.preferred_financial_year === 'FY2026-27'
      ? prefs.preferred_financial_year
      : 'FY2026-27'
  ) as FinancialYearId;

  const emergencyTargetMinor =
    typeof notif.emergency_fund_target_minor === 'number'
      ? notif.emergency_fund_target_minor
      : prefs.emergency_fund_months * 5000000;

  return {
    user: {
      id: profile.id,
      name: profile.full_name,
      preferredName: profile.full_name.split(' ')[0] || profile.full_name,
      email: profile.email,
      dateOfBirth: profile.date_of_birth ?? undefined,
      jurisdiction: 'India',
      taxResidencyStatus: profile.tax_residence || 'Resident & Ordinarily Resident (ROR)',
      preferredCurrency: currency,
      financialYear,
      employmentType: mapEmploymentTypeFromBackend(profile.employment_type),
      primaryGoals: [],
      lastDataSyncAt: profile.updated_at,
      isSimulatedProfile: false,
    },
    preferences: {
      preferredFinancialYear: financialYear,
      displayCurrency: currency,
      minCashReserveMinor: decimalStringToMinor(prefs.minimum_cash_reserve),
      emergencyFundTargetMinor: emergencyTargetMinor,
      planningStyle,
      obligationAlertsEnabled:
        typeof notif.obligation_alerts_enabled === 'boolean'
          ? notif.obligation_alerts_enabled
          : true,
      aiGroundingEnabled: prefs.ai_context_enabled,
    },
  };
}

export function mapAccount(dto: AccountResponse): FinancialAccount {
  const effectiveBalance = dto.calculated_balance ?? dto.recorded_balance ?? '0.00';
  const accountTypeMap: Record<string, FinancialAccount['accountType']> = {
    checking: 'checking',
    current: 'checking',
    savings: 'savings',
    cash: 'savings',
    tax_reserve: 'tax_reserve',
    investment: 'investment',
    credit_card: 'credit_card',
    loan: 'credit_card',
  };

  return {
    id: dto.id,
    name: dto.account_name,
    institution: dto.institution_name,
    accountType: accountTypeMap[dto.account_type] ?? 'savings',
    maskedNumber: dto.masked_account_number,
    balanceMinor: decimalStringToMinor(effectiveBalance),
    balanceDate: dto.recorded_balance_date ?? dto.updated_at.slice(0, 10),
    currency: dto.currency,
    lastSyncedAt: dto.updated_at,
    provenance: (dto.recorded_balance_provenance as RecordProvenance) || 'user_declared',
    archived: Boolean(dto.archived_at) || dto.status === 'archived',
  };
}

export function mapTransaction(
  dto: TransactionResponse,
  accountMap: Map<string, FinancialAccount>,
  categoryMap: Map<string, CategoryResponse>,
): Transaction {
  const account = accountMap.get(dto.account_id);
  const category = dto.category_id ? categoryMap.get(dto.category_id) : undefined;
  const rawMinor = decimalStringToMinor(dto.amount);
  const signedMinor = dto.direction === 'debit' ? -Math.abs(rawMinor) : Math.abs(rawMinor);

  const typeMap: Record<string, TransactionType> = {
    income: 'income',
    essential_expense: 'essential_expense',
    discretionary_expense: 'discretionary_expense',
    recurring_commitment: 'recurring_commitment',
    internal_transfer: 'internal_transfer',
    investment_allocation: 'investment_allocation',
    investment_withdrawal: 'income',
    credit_card_repayment: 'debt_repayment',
    debt_repayment: 'debt_repayment',
    refund: 'income',
  };

  const reviewMap: Record<string, ReviewStatus> = {
    verified: 'verified',
    needs_review: 'needs_review',
    corrected: 'corrected',
    unverified: 'needs_review',
  };

  return {
    id: dto.id,
    date: dto.transaction_date,
    description: dto.description,
    originalDescription: dto.description,
    accountId: dto.account_id,
    accountName: account?.name ?? 'Account',
    category: category?.name ?? dto.transaction_type.replace(/_/g, ' '),
    transactionType: typeMap[dto.transaction_type] ?? 'discretionary_expense',
    amountMinor: signedMinor,
    currency: account?.currency ?? 'INR',
    reviewStatus: reviewMap[dto.verification_status] ?? 'verified',
    sourceName: dto.import_id ? 'Imported Batch' : 'Manual entry',
    sourceKind: dto.provenance === 'imported' ? 'imported' : 'manual',
    provenance: (dto.provenance as RecordProvenance) || 'user_declared',
    notes: dto.notes ?? undefined,
    principalMinor: dto.principal_amount ? decimalStringToMinor(dto.principal_amount) : undefined,
    interestMinor: dto.interest_amount ? decimalStringToMinor(dto.interest_amount) : undefined,
    supportingDocumentId: dto.document_id ?? undefined,
  };
}

export function mapIncomeSource(
  dto: IncomeSourceResponse,
  accountMap: Map<string, FinancialAccount>,
  totalNetMinor: number,
): IncomeSource {
  const netMinor = decimalStringToMinor(dto.expected_net_amount);
  const freqMap: Record<string, IncomeSource['paymentFrequency']> = {
    monthly: 'Monthly',
    quarterly: 'Quarterly',
    irregular: 'Irregular',
    annual: 'Annual',
  };
  const account = dto.account_id ? accountMap.get(dto.account_id) : undefined;
  return {
    id: dto.id,
    name: dto.source_name,
    type: dto.income_type,
    paymentFrequency: freqMap[dto.payment_frequency] ?? 'Monthly',
    grossAmountMinor: decimalStringToMinor(dto.expected_gross_amount),
    netExpectedMinor: netMinor,
    tdsMinor: decimalStringToMinor(dto.expected_tds),
    ytdAmountMinor: netMinor,
    monthlyAverageMinor:
      dto.payment_frequency === 'quarterly'
        ? Math.round(netMinor / 3)
        : dto.payment_frequency === 'annual'
          ? Math.round(netMinor / 12)
          : netMinor,
    receivingAccountId: dto.account_id ?? undefined,
    receivingAccountName: account?.name,
    currency: account?.currency ?? 'INR',
    sharePercent: totalNetMinor > 0 ? Math.round((netMinor / totalNetMinor) * 1000) / 10 : 0,
    provenance: 'user_declared',
    active: dto.status === 'active' && !dto.archived_at,
  };
}

export function mapCommitment(
  dto: CommitmentResponse,
  accountMap: Map<string, FinancialAccount>,
): RecurringCommitment {
  const freqMap: Record<string, RecurringCommitment['cadence']> = {
    monthly: 'Monthly',
    quarterly: 'Quarterly',
    annual: 'Annual',
  };
  const account = dto.account_id ? accountMap.get(dto.account_id) : undefined;
  return {
    id: dto.id,
    title: dto.commitment_name,
    category: dto.commitment_type,
    cadence: freqMap[dto.frequency] ?? 'Monthly',
    nextDueDate: dto.next_due_date,
    amountMinor: decimalStringToMinor(dto.amount),
    currency: account?.currency ?? 'INR',
    accountId: dto.account_id ?? undefined,
    accountName: account?.name ?? 'Unassigned account',
    essential: dto.is_mandatory,
    active: dto.status === 'active' && !dto.archived_at,
    provenance: 'user_declared',
  };
}

export function mapAsset(dto: AssetResponse): AssetLiabilityItem {
  const effectiveStr = dto.current_effective_value ?? dto.acquisition_value;
  return {
    id: dto.id,
    name: dto.asset_name,
    kind: 'asset',
    category: dto.asset_type,
    amountMinor: decimalStringToMinor(effectiveStr),
    currency: 'INR',
    liquidityLabel: dto.linked_account_id ? 'Account-linked' : 'Declared asset',
    valuationDate: dto.latest_valuation_date ?? dto.acquisition_date ?? dto.updated_at.slice(0, 10),
    ownershipPercent: Number.parseFloat(dto.ownership_percentage) || 100,
    sourceName: 'PostgreSQL Record',
    provenance: (dto.latest_valuation_provenance as RecordProvenance) || 'user_declared',
    archived: Boolean(dto.archived_at),
  };
}

export function mapLiability(dto: LiabilityResponse): AssetLiabilityItem {
  const outstandingStr = dto.current_outstanding_principal ?? dto.original_principal;
  return {
    id: dto.id,
    name: dto.liability_name,
    kind: 'liability',
    category: dto.liability_type,
    amountMinor: decimalStringToMinor(outstandingStr),
    currency: 'INR',
    liquidityLabel: 'Liability',
    valuationDate: dto.latest_balance_date ?? dto.start_date ?? dto.updated_at.slice(0, 10),
    lender: dto.lender,
    interestRatePercent: Number.parseFloat(dto.interest_rate) || 0,
    emiMinor: dto.emi_amount ? decimalStringToMinor(dto.emi_amount) : undefined,
    sourceName: dto.lender,
    provenance: (dto.latest_balance_provenance as RecordProvenance) || 'user_declared',
    archived: Boolean(dto.archived_at) || dto.status === 'archived',
  };
}

export function mapGoal(dto: GoalResponse): FinancialGoal {
  const pct = Number.parseFloat(dto.completion_percentage) || 0;
  return {
    id: dto.id,
    title: dto.goal_name,
    targetAmountMinor: decimalStringToMinor(dto.target_amount),
    currentAmountMinor: decimalStringToMinor(dto.funded_amount),
    targetDate: dto.target_date,
    currency: 'INR',
    priority: dto.priority === 'high' ? 'High' : 'Medium',
    statusLabel:
      dto.status === 'completed' || pct >= 100
        ? 'Completed'
        : pct >= 50
          ? 'On track'
          : 'Funding in progress',
    archived: Boolean(dto.archived_at) || dto.status === 'archived',
  };
}

export function mapDocument(dto: DocumentResponse): FinancialDocument {
  const sizeKb = Math.max(1, Math.round(dto.file_size / 1024));
  const statusMap: Record<string, FinancialDocument['status']> = {
    verified: 'verified',
    needs_review: 'needs_review',
    corrected: 'corrected',
    missing: 'missing',
  };
  const period =
    dto.period_start && dto.period_end ? `${dto.period_start} to ${dto.period_end}` : undefined;
  return {
    id: dto.id,
    title: dto.original_filename,
    category: (dto.document_type as DocumentCategory) || 'other',
    financialPeriod: period,
    uploadedAt: dto.uploaded_at,
    status: statusMap[dto.verification_status] ?? 'needs_review',
    fileSizeLabel: sizeKb >= 1024 ? `${(sizeKb / 1024).toFixed(1)} MB` : `${sizeKb} KB`,
    mimeType: dto.mime_type ?? undefined,
    sourceName: 'Document Registry',
    archived: Boolean(dto.archived_at),
  };
}

export function mapDataSource(dto: DataSourceResponse): DataSource {
  const typeMap: Record<string, DataSource['sourceType']> = {
    bank_account: 'bank_csv',
    credit_card: 'bank_csv',
    employment_income: 'payslip_pdf',
    investment_account: 'investment_statement',
    manual_declaration: 'manual_records',
  };
  const statusMap: Record<string, DataSource['processingStatus']> = {
    connected: 'ready',
    active: 'ready',
    manual: 'ready',
    stale: 'pending_review',
    attention_required: 'error',
    archived: 'ready',
  };
  return {
    id: dto.id,
    name: dto.source_name,
    sourceType: typeMap[dto.source_type] ?? 'manual_records',
    associatedAccount: dto.linked_account_id ?? 'User-declared source',
    availablePeriod: 'Current FY',
    freshnessLabel: 'Synced',
    lastImportAt: dto.updated_at,
    recordCount: 0,
    processingStatus: statusMap[dto.status] ?? 'ready',
    qualityScorePercent: 100,
    archived: dto.status === 'archived',
  };
}

export function mapImportBatch(dto: ImportBatchResponse): ImportJob {
  const statusMap: Record<string, ImportJob['status']> = {
    uploaded: 'uploaded',
    awaiting_review: 'awaiting_review',
    completed: 'completed',
    partially_completed: 'partially_completed',
    failed: 'failed',
  };
  return {
    id: dto.id,
    documentId: dto.document_id ?? undefined,
    fileName: dto.document_id ? `Document ${dto.document_id.slice(0, 8)}` : 'Import Batch',
    documentCategory: 'bank_statement',
    sourceId: dto.source_id ?? '',
    sourceName: dto.source_id ? `Source ${dto.source_id.slice(0, 8)}` : 'Direct Upload',
    startedAt: dto.started_at,
    recordsParsed: dto.total_records,
    acceptedRecords: dto.accepted_records,
    duplicatesSkipped: dto.duplicate_records,
    rejectedCount: dto.rejected_records,
    reviewRequiredCount: dto.review_required_records,
    status: statusMap[dto.processing_status] ?? 'awaiting_review',
  };
}
