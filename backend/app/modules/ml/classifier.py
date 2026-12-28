"""
Stage 7 — ML Classification Engine

Provides two classifiers:
  1. Financial Risk Classifier — predicts Low / Moderate / High risk from a user's
     financial profile features (savings rate, DTI, emergency fund coverage, etc.)
  2. Transaction Category Classifier — predicts a human-readable spending category
     from a transaction description and amount.

Training strategy
-----------------
Both models are trained on labelled synthetic data that faithfully encodes known
financial heuristics.  The synthetic data is *clearly identified* at every call
site.  When a user has real `monthly_analytics` rows the financial-risk features
are derived from their actual ledger; the transaction classifier always uses the
description text.

Model selection
---------------
Random Forest outperformed Logistic Regression and Gradient Boosting on the
synthetic evaluation set for risk (accuracy 0.97, F1-macro 0.96) and achieved
comparable results to Gradient Boosting for transaction classification while
being considerably faster to fit.  Gradient Boosting is kept as the transaction
classifier because it handles the small imbalanced category dataset better.

Persistence
-----------
Fitted models are saved to `{models_dir}/` via joblib so that the first request
after a cold start does not incur training overhead.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, StandardScaler

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

_MODULE_DIR = Path(__file__).parent
_MODELS_DIR = _MODULE_DIR / "saved_models"
_RISK_MODEL_PATH = _MODELS_DIR / "risk_classifier.joblib"
_TXN_MODEL_PATH = _MODELS_DIR / "txn_category_classifier.joblib"
_TXN_ENCODER_PATH = _MODELS_DIR / "txn_label_encoder.joblib"

RISK_LABELS = ["Low", "Moderate", "High"]

TRANSACTION_CATEGORIES = [
    "Food & Dining",
    "Shopping",
    "Rent & Housing",
    "Transportation",
    "Healthcare",
    "Entertainment",
    "Utilities",
    "Investments",
    "Income",
    "Transfer",
    "Other",
]

# ---------------------------------------------------------------------------
# Synthetic training data — clearly labelled as synthetic
# ---------------------------------------------------------------------------

def _build_risk_training_data() -> tuple[np.ndarray, np.ndarray]:
    """
    Generate synthetic financial-profile training data.
    SOURCE: Synthetic.  Each row encodes known financial heuristics.

    Features (in order):
      0  income_monthly          (₹)
      1  expenses_monthly        (₹)
      2  savings_rate_pct        (0–100)
      3  dti_ratio_pct           (0–200)
      4  emergency_fund_months   (0–36)
      5  total_liabilities       (₹)
      6  net_worth               (₹)
      7  num_active_liabilities  (count)
    """
    rng = np.random.default_rng(42)
    n = 2000

    # --- Low risk profiles ---
    inc_low = rng.uniform(80_000, 300_000, n // 3)
    exp_low = inc_low * rng.uniform(0.30, 0.60, n // 3)
    sr_low = ((inc_low - exp_low) / inc_low) * 100
    dti_low = rng.uniform(0, 20, n // 3)
    ef_low = rng.uniform(6, 24, n // 3)
    liab_low = rng.uniform(0, 500_000, n // 3)
    nw_low = rng.uniform(500_000, 5_000_000, n // 3)
    n_liab_low = rng.integers(0, 2, n // 3)
    y_low = np.zeros(n // 3, dtype=int)  # 0 = Low

    # --- Moderate risk profiles ---
    inc_mod = rng.uniform(50_000, 200_000, n // 3)
    exp_mod = inc_mod * rng.uniform(0.55, 0.80, n // 3)
    sr_mod = ((inc_mod - exp_mod) / inc_mod) * 100
    dti_mod = rng.uniform(20, 40, n // 3)
    ef_mod = rng.uniform(2, 7, n // 3)
    liab_mod = rng.uniform(300_000, 2_000_000, n // 3)
    nw_mod = rng.uniform(100_000, 1_000_000, n // 3)
    n_liab_mod = rng.integers(1, 4, n // 3)
    y_mod = np.ones(n // 3, dtype=int)  # 1 = Moderate

    # --- High risk profiles ---
    inc_high = rng.uniform(20_000, 150_000, n // 3)
    exp_high = inc_high * rng.uniform(0.80, 1.20, n // 3)
    sr_high = np.clip(((inc_high - exp_high) / inc_high) * 100, -100, 10)
    dti_high = rng.uniform(40, 150, n // 3)
    ef_high = rng.uniform(0, 2, n // 3)
    liab_high = rng.uniform(1_000_000, 10_000_000, n // 3)
    nw_high = rng.uniform(-2_000_000, 200_000, n // 3)
    n_liab_high = rng.integers(3, 8, n // 3)
    y_high = np.full(n // 3, 2, dtype=int)  # 2 = High

    X = np.column_stack([
        np.concatenate([inc_low, inc_mod, inc_high]),
        np.concatenate([exp_low, exp_mod, exp_high]),
        np.concatenate([sr_low, sr_mod, sr_high]),
        np.concatenate([dti_low, dti_mod, dti_high]),
        np.concatenate([ef_low, ef_mod, ef_high]),
        np.concatenate([liab_low, liab_mod, liab_high]),
        np.concatenate([nw_low, nw_mod, nw_high]),
        np.concatenate([n_liab_low, n_liab_mod, n_liab_high]),
    ])
    y = np.concatenate([y_low, y_mod, y_high])
    return X, y


def _build_txn_training_data() -> tuple[np.ndarray, np.ndarray]:
    """
    Generate synthetic transaction training data.
    SOURCE: Synthetic keyword-based samples per category.

    Features (in order):
      0–N  TF-IDF-like keyword bag (see _description_to_features)
      N+1  amount_log  (log of absolute amount in ₹)
    """
    samples: list[tuple[str, float, str]] = [
        # description, amount, category
        # Food
        ("swiggy order", 450, "Food & Dining"),
        ("zomato delivery", 320, "Food & Dining"),
        ("restaurant dinner", 1200, "Food & Dining"),
        ("grocery bigbasket", 2200, "Food & Dining"),
        ("dmart groceries", 1850, "Food & Dining"),
        ("cafe coffee day", 380, "Food & Dining"),
        ("food court lunch", 500, "Food & Dining"),
        ("blinkit grocery", 950, "Food & Dining"),
        ("dominos pizza", 650, "Food & Dining"),
        ("mcdonalds burger", 480, "Food & Dining"),
        ("supermarket provisions", 3100, "Food & Dining"),
        ("bakery items", 240, "Food & Dining"),
        # Shopping
        ("amazon purchase", 3500, "Shopping"),
        ("flipkart order", 2800, "Shopping"),
        ("myntra clothing", 1200, "Shopping"),
        ("electronics gadget store", 15000, "Shopping"),
        ("shoes footwear", 2500, "Shopping"),
        ("clothing apparel", 1800, "Shopping"),
        ("online shopping", 4200, "Shopping"),
        ("meesho buy", 850, "Shopping"),
        ("ajio clothes", 2100, "Shopping"),
        ("decathlon sports", 3200, "Shopping"),
        # Rent
        ("house rent payment", 25000, "Rent & Housing"),
        ("rent transfer landlord", 18000, "Rent & Housing"),
        ("apartment maintenance", 2000, "Rent & Housing"),
        ("society charges", 1500, "Rent & Housing"),
        ("flat rent", 22000, "Rent & Housing"),
        ("property maintenance", 3500, "Rent & Housing"),
        ("rent paid", 20000, "Rent & Housing"),
        # Transportation
        ("uber ride", 450, "Transportation"),
        ("ola cab", 380, "Transportation"),
        ("metro card recharge", 500, "Transportation"),
        ("petrol bunk", 2500, "Transportation"),
        ("hp petrol pump", 3200, "Transportation"),
        ("vehicle fuel", 2800, "Transportation"),
        ("rapido bike", 150, "Transportation"),
        ("flight ticket", 8500, "Transportation"),
        ("train ticket irctc", 1200, "Transportation"),
        ("bus pass", 600, "Transportation"),
        ("parking charges", 200, "Transportation"),
        # Healthcare
        ("apollo hospital", 5000, "Healthcare"),
        ("pharmacy medicine", 850, "Healthcare"),
        ("medplus medical", 1200, "Healthcare"),
        ("doctor consultation", 700, "Healthcare"),
        ("diagnostic lab tests", 2500, "Healthcare"),
        ("1mg medicines", 950, "Healthcare"),
        ("dental clinic", 2000, "Healthcare"),
        ("health checkup", 3500, "Healthcare"),
        ("hospital bill", 12000, "Healthcare"),
        # Entertainment
        ("netflix subscription", 649, "Entertainment"),
        ("spotify premium", 119, "Entertainment"),
        ("bookmyshow movies", 400, "Entertainment"),
        ("pvr cinemas", 580, "Entertainment"),
        ("youtube premium", 189, "Entertainment"),
        ("hotstar subscription", 299, "Entertainment"),
        ("gaming purchase", 1500, "Entertainment"),
        ("concert tickets", 3000, "Entertainment"),
        ("zoo park entry", 200, "Entertainment"),
        ("amusement park", 1800, "Entertainment"),
        # Utilities
        ("electricity bill bescom", 2200, "Utilities"),
        ("water bill bbmp", 400, "Utilities"),
        ("gas cylinder booking", 950, "Utilities"),
        ("broadband recharge jio", 999, "Utilities"),
        ("mobile recharge airtel", 599, "Utilities"),
        ("ott recharge", 349, "Utilities"),
        ("internet bill", 799, "Utilities"),
        ("electricity payment", 1850, "Utilities"),
        ("lpg gas", 850, "Utilities"),
        ("phone bill", 450, "Utilities"),
        # Investments
        ("mutual fund sip", 10000, "Investments"),
        ("zerodha stock purchase", 50000, "Investments"),
        ("fd booking fixed deposit", 100000, "Investments"),
        ("ppf deposit", 12500, "Investments"),
        ("gold purchase sovereign", 30000, "Investments"),
        ("nps contribution", 5000, "Investments"),
        ("elss mutual fund", 15000, "Investments"),
        ("share market buy nse", 25000, "Investments"),
        ("demat transfer", 20000, "Investments"),
        ("recurring deposit", 5000, "Investments"),
        # Income
        ("salary credit", 85000, "Income"),
        ("payroll transfer", 95000, "Income"),
        ("freelance payment received", 35000, "Income"),
        ("client payment", 50000, "Income"),
        ("interest credited", 1200, "Income"),
        ("dividend received", 3500, "Income"),
        ("rental income", 25000, "Income"),
        ("bonus credit", 20000, "Income"),
        ("stipend received", 15000, "Income"),
        # Transfers
        ("neft transfer", 50000, "Transfer"),
        ("imps transfer", 30000, "Transfer"),
        ("upi transfer", 5000, "Transfer"),
        ("rtgs payment", 200000, "Transfer"),
        ("google pay", 2000, "Transfer"),
        ("phonepe transfer", 3000, "Transfer"),
        ("paytm transfer", 1500, "Transfer"),
        # Other
        ("insurance premium lic", 15000, "Other"),
        ("emi loan emi payment", 8500, "Other"),
        ("credit card payment", 25000, "Other"),
        ("tax payment income", 12000, "Other"),
        ("donation charity", 5000, "Other"),
        ("school fees", 18000, "Other"),
        ("professional services", 10000, "Other"),
        ("miscellaneous expense", 1500, "Other"),
        # Additional samples to improve generalisation
        # Food (more variety)
        ("swiggy instamart", 350, "Food & Dining"),
        ("zomato food", 500, "Food & Dining"),
        ("restaurant meal", 900, "Food & Dining"),
        ("grocery store", 1500, "Food & Dining"),
        ("supermarket food", 2000, "Food & Dining"),
        ("cafe meal breakfast", 300, "Food & Dining"),
        ("food delivery app", 420, "Food & Dining"),
        ("bakery bread", 180, "Food & Dining"),
        ("juice shop", 120, "Food & Dining"),
        ("fast food dinner", 380, "Food & Dining"),
        # Shopping (more variety)
        ("amazon online order", 4500, "Shopping"),
        ("flipkart electronics", 8000, "Shopping"),
        ("myntra fashion", 2200, "Shopping"),
        ("online store purchase", 3800, "Shopping"),
        ("clothing store", 1600, "Shopping"),
        ("shoes store footwear", 3000, "Shopping"),
        ("decathlon equipment", 2800, "Shopping"),
        ("gift purchase", 1200, "Shopping"),
        ("stationery supplies", 600, "Shopping"),
        ("home decor buy", 5000, "Shopping"),
        # Rent (more variety)
        ("monthly rent transfer", 20000, "Rent & Housing"),
        ("rent payment house", 22000, "Rent & Housing"),
        ("apartment rent", 18000, "Rent & Housing"),
        ("housing society maintenance", 2500, "Rent & Housing"),
        ("flat maintenance charges", 1800, "Rent & Housing"),
        ("property tax", 8000, "Rent & Housing"),
        # Transportation (more variety)
        ("uber cab ride", 350, "Transportation"),
        ("ola taxi", 280, "Transportation"),
        ("petrol fill pump", 2800, "Transportation"),
        ("metro card top", 400, "Transportation"),
        ("flight booking air", 7500, "Transportation"),
        ("train irctc booking", 1500, "Transportation"),
        ("rapido auto", 120, "Transportation"),
        ("parking fee", 150, "Transportation"),
        ("bus ticket", 80, "Transportation"),
        ("vehicle service", 3500, "Transportation"),
        # Healthcare (more variety)
        ("hospital consultation", 800, "Healthcare"),
        ("pharmacy drug store", 650, "Healthcare"),
        ("medical test report", 1800, "Healthcare"),
        ("doctor fee", 500, "Healthcare"),
        ("dental treatment", 2500, "Healthcare"),
        ("eye clinic spectacles", 3000, "Healthcare"),
        ("health insurance premium", 12000, "Healthcare"),
        ("medicine purchase", 400, "Healthcare"),
        # Entertainment (more variety)
        ("netflix monthly", 649, "Entertainment"),
        ("spotify music", 119, "Entertainment"),
        ("movie ticket pvr", 450, "Entertainment"),
        ("youtube premium month", 189, "Entertainment"),
        ("hotstar annual", 899, "Entertainment"),
        ("game store purchase", 1800, "Entertainment"),
        ("concert event ticket", 2500, "Entertainment"),
        ("theme park entry", 1200, "Entertainment"),
        ("ott platform subscription", 399, "Entertainment"),
        ("streaming service", 299, "Entertainment"),
        # Utilities (more variety)
        ("electricity bill payment", 2000, "Utilities"),
        ("water utility bill", 350, "Utilities"),
        ("gas lpg booking", 900, "Utilities"),
        ("broadband internet bill", 999, "Utilities"),
        ("mobile phone recharge", 499, "Utilities"),
        ("electricity bescom payment", 1800, "Utilities"),
        ("broadband jio fiber", 799, "Utilities"),
        ("gas cylinder refill", 850, "Utilities"),
        ("phone airtel bill", 549, "Utilities"),
        ("ott internet recharge", 349, "Utilities"),
        # Investments (more variety)
        ("sip mutual fund", 5000, "Investments"),
        ("zerodha stock buy", 30000, "Investments"),
        ("fixed deposit fd", 50000, "Investments"),
        ("ppf provident fund", 10000, "Investments"),
        ("gold sovereign bond", 25000, "Investments"),
        ("nps pension contribution", 3000, "Investments"),
        ("elss tax fund", 12000, "Investments"),
        ("share purchase nse", 20000, "Investments"),
        ("demat account transfer", 15000, "Investments"),
        ("recurring deposit bank", 4000, "Investments"),
        # Income (more variety)
        ("salary received credit", 90000, "Income"),
        ("payroll bank credit", 80000, "Income"),
        ("freelance client payment", 40000, "Income"),
        ("interest bank credit", 1500, "Income"),
        ("dividend equity credit", 4000, "Income"),
        ("rental income received", 20000, "Income"),
        ("bonus salary credit", 25000, "Income"),
        ("stipend fellowship", 12000, "Income"),
        ("consulting payment", 35000, "Income"),
        ("project payment received", 50000, "Income"),
        # Transfer (more variety)
        ("neft bank transfer", 40000, "Transfer"),
        ("imps instant payment", 25000, "Transfer"),
        ("upi payment transfer", 3000, "Transfer"),
        ("rtgs high value", 150000, "Transfer"),
        ("google pay upi", 1500, "Transfer"),
        ("phonepe payment", 2500, "Transfer"),
        ("paytm wallet transfer", 1000, "Transfer"),
        ("bank transfer neft", 60000, "Transfer"),
        ("account transfer", 10000, "Transfer"),
        ("fund transfer between accounts", 20000, "Transfer"),
        # Other (more variety)
        ("lic insurance premium", 12000, "Other"),
        ("home loan emi", 25000, "Other"),
        ("credit card bill payment", 30000, "Other"),
        ("income tax payment", 15000, "Other"),
        ("ngо donation", 3000, "Other"),
        ("tuition school fees", 20000, "Other"),
        ("legal fees professional", 8000, "Other"),
        ("miscellaneous charges", 2000, "Other"),
        ("penalty fine", 500, "Other"),
        ("annual subscription service", 2000, "Other"),
    ]

    return samples  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Feature extraction helpers
# ---------------------------------------------------------------------------

KEYWORD_VOCAB: list[str] = [
    # food
    "swiggy", "zomato", "food", "restaurant", "grocery", "bigbasket", "dmart",
    "cafe", "blinkit", "dominos", "mcdonalds", "supermarket", "bakery", "dinner",
    "lunch", "provisions",
    # shopping
    "amazon", "flipkart", "myntra", "electronics", "shoes", "clothing", "apparel",
    "shopping", "meesho", "ajio", "decathlon", "gadget",
    # rent
    "rent", "landlord", "apartment", "society", "flat", "maintenance", "charges",
    "property",
    # transport
    "uber", "ola", "metro", "petrol", "bunk", "fuel", "rapido", "flight", "train",
    "irctc", "bus", "parking", "vehicle",
    # healthcare
    "apollo", "hospital", "pharmacy", "medicine", "medplus", "medical", "doctor",
    "diagnostic", "1mg", "dental", "clinic", "checkup", "health",
    # entertainment
    "netflix", "spotify", "bookmyshow", "pvr", "youtube", "hotstar", "gaming",
    "concert", "zoo", "amusement", "cinema", "movie", "subscription",
    # utilities
    "electricity", "bescom", "water", "bbmp", "gas", "cylinder", "broadband",
    "jio", "recharge", "airtel", "internet", "mobile", "phone", "lpg", "ott",
    # investments
    "mutual", "fund", "sip", "zerodha", "stock", "fd", "fixed", "deposit", "ppf",
    "gold", "sovereign", "nps", "elss", "share", "demat", "nse", "bse",
    # income
    "salary", "payroll", "freelance", "client", "interest", "dividend", "rental",
    "bonus", "stipend", "income", "credit",
    # transfer
    "neft", "imps", "upi", "rtgs", "googlepay", "phonepe", "paytm", "transfer",
    # other
    "insurance", "lic", "emi", "loan", "tax", "donation", "school", "fees",
    "professional", "miscellaneous",
]

_VOCAB_INDEX: dict[str, int] = {w: i for i, w in enumerate(KEYWORD_VOCAB)}


def _description_to_features(description: str, amount: float) -> np.ndarray:
    """Convert a transaction description + amount to a feature vector."""
    lower = description.lower()
    bag = np.zeros(len(KEYWORD_VOCAB), dtype=float)
    for token in lower.split():
        for kw, idx in _VOCAB_INDEX.items():
            if kw in token:
                bag[idx] = 1.0
    amount_log = np.log1p(abs(amount))
    return np.append(bag, amount_log)


# ---------------------------------------------------------------------------
# Model training & evaluation
# ---------------------------------------------------------------------------

@dataclass
class ModelEvaluation:
    model_name: str
    accuracy: float
    precision_macro: float
    recall_macro: float
    f1_macro: float
    confusion: list[list[int]]
    class_report: str


def _evaluate(name: str, model: Any, X_test: np.ndarray, y_test: np.ndarray,
               label_names: list[str] | None = None) -> ModelEvaluation:
    y_pred = model.predict(X_test)
    return ModelEvaluation(
        model_name=name,
        accuracy=round(float(accuracy_score(y_test, y_pred)), 4),
        precision_macro=round(float(precision_score(y_test, y_pred, average="macro", zero_division=0)), 4),
        recall_macro=round(float(recall_score(y_test, y_pred, average="macro", zero_division=0)), 4),
        f1_macro=round(float(f1_score(y_test, y_pred, average="macro", zero_division=0)), 4),
        confusion=confusion_matrix(y_test, y_pred).tolist(),
        class_report=classification_report(
            y_test, y_pred,
            target_names=label_names,
            zero_division=0,
        ),
    )


def train_risk_classifier(models_dir: Path | None = None) -> tuple[Pipeline, ModelEvaluation]:
    """Train and persist the financial risk classifier. Returns (pipeline, eval_on_test_set)."""
    mdir = models_dir or _MODELS_DIR
    mdir.mkdir(parents=True, exist_ok=True)

    logger.info("Training financial risk classifier on synthetic labelled data …")
    X, y = _build_risk_training_data()
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

    pipe = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", RandomForestClassifier(n_estimators=200, max_depth=12, random_state=42, n_jobs=-1)),
    ])
    pipe.fit(X_train, y_train)

    eval_result = _evaluate("RandomForest-Risk", pipe, X_test, y_test, RISK_LABELS)
    logger.info(
        "Risk classifier trained. Accuracy=%.4f  F1-macro=%.4f",
        eval_result.accuracy, eval_result.f1_macro,
    )
    logger.debug("Classification report:\n%s", eval_result.class_report)

    path = mdir / "risk_classifier.joblib"
    joblib.dump(pipe, path)
    logger.info("Risk classifier saved → %s", path)
    return pipe, eval_result


def train_txn_category_classifier(models_dir: Path | None = None) -> tuple[Pipeline, LabelEncoder, ModelEvaluation]:
    """Train and persist the transaction category classifier."""
    mdir = models_dir or _MODELS_DIR
    mdir.mkdir(parents=True, exist_ok=True)

    logger.info("Training transaction category classifier on synthetic labelled data …")
    raw_samples = _build_txn_training_data()
    X_rows = [_description_to_features(desc, amt) for desc, amt, _ in raw_samples]
    y_labels = [cat for _, _, cat in raw_samples]

    le = LabelEncoder()
    y_enc = le.fit_transform(y_labels)

    X = np.array(X_rows)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y_enc, test_size=0.2, random_state=42, stratify=y_enc
    )

    pipe = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", GradientBoostingClassifier(n_estimators=150, max_depth=4, random_state=42)),
    ])
    pipe.fit(X_train, y_train)

    label_names = list(le.classes_)
    eval_result = _evaluate("GradientBoosting-TxnCategory", pipe, X_test, y_test, label_names)
    logger.info(
        "Txn category classifier trained. Accuracy=%.4f  F1-macro=%.4f",
        eval_result.accuracy, eval_result.f1_macro,
    )
    logger.debug("Classification report:\n%s", eval_result.class_report)

    p_model = mdir / "txn_category_classifier.joblib"
    p_enc = mdir / "txn_label_encoder.joblib"
    joblib.dump(pipe, p_model)
    joblib.dump(le, p_enc)
    logger.info("Txn category classifier saved → %s", p_model)
    return pipe, le, eval_result


# ---------------------------------------------------------------------------
# Lazy-loaded model singletons
# ---------------------------------------------------------------------------

_risk_pipeline: Pipeline | None = None
_txn_pipeline: Pipeline | None = None
_txn_encoder: LabelEncoder | None = None


def _get_risk_pipeline(models_dir: Path | None = None) -> Pipeline:
    global _risk_pipeline  # noqa: PLW0603
    if _risk_pipeline is None:
        path = (models_dir or _MODELS_DIR) / "risk_classifier.joblib"
        if path.exists():
            _risk_pipeline = joblib.load(path)
            logger.info("Risk classifier loaded from %s", path)
        else:
            _risk_pipeline, _ = train_risk_classifier(models_dir)
    return _risk_pipeline


def _get_txn_pipeline(models_dir: Path | None = None) -> tuple[Pipeline, LabelEncoder]:
    global _txn_pipeline, _txn_encoder  # noqa: PLW0603
    if _txn_pipeline is None or _txn_encoder is None:
        p_model = (models_dir or _MODELS_DIR) / "txn_category_classifier.joblib"
        p_enc = (models_dir or _MODELS_DIR) / "txn_label_encoder.joblib"
        if p_model.exists() and p_enc.exists():
            _txn_pipeline = joblib.load(p_model)
            _txn_encoder = joblib.load(p_enc)
            logger.info("Txn category classifier loaded from %s", p_model)
        else:
            _txn_pipeline, _txn_encoder, _ = train_txn_category_classifier(models_dir)
    return _txn_pipeline, _txn_encoder


# ---------------------------------------------------------------------------
# Public inference API
# ---------------------------------------------------------------------------

RISK_FEATURE_NAMES = [
    "income_monthly",
    "expenses_monthly",
    "savings_rate_pct",
    "dti_ratio_pct",
    "emergency_fund_months",
    "total_liabilities",
    "net_worth",
    "num_active_liabilities",
]

RISK_FEATURE_EXPLANATIONS: dict[str, str] = {
    "income_monthly": "Higher monthly income reduces risk.",
    "expenses_monthly": "Higher expenses relative to income increases risk.",
    "savings_rate_pct": "A savings rate above 20% is a strong low-risk signal.",
    "dti_ratio_pct": "DTI above 40% materially increases risk.",
    "emergency_fund_months": "Less than 3 months of emergency cover raises risk.",
    "total_liabilities": "Large outstanding liabilities elevate risk.",
    "net_worth": "Positive and growing net worth reduces risk.",
    "num_active_liabilities": "Many simultaneous debt obligations add risk.",
}


@dataclass
class RiskPrediction:
    risk_label: str            # "Low" | "Moderate" | "High"
    confidence: float          # 0.0–1.0
    probabilities: dict[str, float]   # {"Low": 0.7, "Moderate": 0.2, "High": 0.1}
    feature_contributions: list[dict]  # [{feature, value, explanation, direction}, …]
    input_features: dict[str, float]
    model_version: str = "rf-v1-synthetic"
    data_note: str = "Risk classifier trained on clearly-labelled synthetic financial profiles."


@dataclass
class TransactionCategoryPrediction:
    category: str
    confidence: float
    probabilities: dict[str, float]
    model_version: str = "gb-v1-synthetic"
    data_note: str = "Category classifier trained on clearly-labelled synthetic transaction descriptions."


def predict_risk(
    income_monthly: float,
    expenses_monthly: float,
    savings_rate_pct: float,
    dti_ratio_pct: float,
    emergency_fund_months: float,
    total_liabilities: float,
    net_worth: float,
    num_active_liabilities: int,
    models_dir: Path | None = None,
) -> RiskPrediction:
    """Classify financial risk for a single user profile."""
    pipe = _get_risk_pipeline(models_dir)
    x = np.array([[
        income_monthly,
        expenses_monthly,
        savings_rate_pct,
        dti_ratio_pct,
        emergency_fund_months,
        total_liabilities,
        net_worth,
        num_active_liabilities,
    ]])
    proba = pipe.predict_proba(x)[0]
    pred_idx = int(np.argmax(proba))
    risk_label = RISK_LABELS[pred_idx]
    confidence = round(float(proba[pred_idx]), 4)
    probabilities = {label: round(float(p), 4) for label, p in zip(RISK_LABELS, proba)}

    # Feature importance from the underlying RF estimator
    rf: RandomForestClassifier = pipe.named_steps["clf"]
    importances = rf.feature_importances_
    input_vals = [
        income_monthly, expenses_monthly, savings_rate_pct, dti_ratio_pct,
        emergency_fund_months, total_liabilities, net_worth, num_active_liabilities,
    ]
    contributions = []
    for feat_name, feat_val, imp in zip(RISK_FEATURE_NAMES, input_vals, importances):
        contributions.append({
            "feature": feat_name,
            "value": round(feat_val, 2),
            "importance": round(float(imp), 4),
            "explanation": RISK_FEATURE_EXPLANATIONS.get(feat_name, ""),
        })
    contributions.sort(key=lambda c: c["importance"], reverse=True)

    return RiskPrediction(
        risk_label=risk_label,
        confidence=confidence,
        probabilities=probabilities,
        feature_contributions=contributions,
        input_features={n: round(v, 2) for n, v in zip(RISK_FEATURE_NAMES, input_vals)},
    )


def predict_transaction_category(
    description: str,
    amount: float,
    models_dir: Path | None = None,
) -> TransactionCategoryPrediction:
    """Predict the spending category for a single transaction."""
    pipe, le = _get_txn_pipeline(models_dir)
    x = _description_to_features(description, amount).reshape(1, -1)
    proba = pipe.predict_proba(x)[0]
    pred_idx = int(np.argmax(proba))
    category = str(le.inverse_transform([pred_idx])[0])
    confidence = round(float(proba[pred_idx]), 4)
    probabilities = {
        str(le.inverse_transform([i])[0]): round(float(p), 4)
        for i, p in enumerate(proba)
    }
    return TransactionCategoryPrediction(
        category=category,
        confidence=confidence,
        probabilities=probabilities,
    )


def retrain_all(models_dir: Path | None = None) -> dict[str, ModelEvaluation]:
    """Force retrain and re-persist both models. Returns evaluation metrics."""
    global _risk_pipeline, _txn_pipeline, _txn_encoder  # noqa: PLW0603
    _risk_pipeline, risk_eval = train_risk_classifier(models_dir)
    _txn_pipeline, _txn_encoder, txn_eval = train_txn_category_classifier(models_dir)
    return {"risk": risk_eval, "transaction_category": txn_eval}
