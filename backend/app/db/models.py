"""Central SQLAlchemy model registry for Alembic metadata discovery."""

from app.modules.auth.models import AuthSession
from app.modules.documents.models import (
    DataSource,
    Document,
    DocumentAssetLink,
    DocumentCommitmentLink,
    DocumentGoalLink,
    DocumentIncomeSourceLink,
    DocumentLiabilityLink,
    DocumentTransactionLink,
    ImportBatch,
    ImportRecord,
)
from app.modules.etl.models import EtlRun
from app.modules.extraction.models import ExtractedRecord, ExtractionRun
from app.modules.finance.models import (
    AccountBalanceSnapshot,
    FinancialAccount,
    IncomeSource,
    RecurringCommitment,
    Transaction,
    TransactionCategory,
)
from app.modules.genai.models import (
    AiConversation,
    AiMessage,
    FinancialReport,
    GeneratedContent,
)
from app.modules.imports.models import ImportAppliedRecord, ImportApprovalAudit
from app.modules.intelligence.models import (
    ActionEvidence,
    ActionPlan,
    ActionTask,
    FinancialScenario,
    FinancialSnapshot,
    ForecastRun,
    ForecastValue,
    ScenarioStrategy,
    TaxAssessment,
    TaxReserve,
    TaxReserveAllocation,
)
from app.modules.twin.models import (
    Asset,
    AssetValuation,
    FinancialGoal,
    GoalAllocation,
    Liability,
    LiabilityBalanceSnapshot,
)
from app.modules.users.models import User, UserPreference

__all__ = [
    "AccountBalanceSnapshot",
    "ActionEvidence",
    "ExtractedRecord",
    "ExtractionRun",
    "ActionPlan",
    "ActionTask",
    "AiConversation",
    "AiMessage",
    "Asset",
    "AssetValuation",
    "AuthSession",
    "DataSource",
    "Document",
    "DocumentAssetLink",
    "EtlRun",
    "DocumentCommitmentLink",
    "DocumentGoalLink",
    "DocumentIncomeSourceLink",
    "DocumentLiabilityLink",
    "DocumentTransactionLink",
    "FinancialAccount",
    "FinancialGoal",
    "FinancialReport",
    "FinancialScenario",
    "FinancialSnapshot",
    "ForecastRun",
    "ForecastValue",
    "GeneratedContent",
    "GoalAllocation",
    "ImportAppliedRecord",
    "ImportApprovalAudit",
    "ImportBatch",
    "ImportRecord",
    "IncomeSource",
    "Liability",
    "LiabilityBalanceSnapshot",
    "RecurringCommitment",
    "ScenarioStrategy",
    "TaxAssessment",
    "TaxReserve",
    "TaxReserveAllocation",
    "Transaction",
    "TransactionCategory",
    "User",
    "UserPreference",
]
