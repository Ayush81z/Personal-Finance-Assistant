"""
Stage 9 — Financial Behaviour Clustering

Groups financial profiles into descriptive behaviour clusters using K-Means.
Silhouette score is used to validate cluster separation.
PCA is applied for internal diagnostics (not exposed in the API).

Cluster labels are descriptive, not judgements:
  0 — Savings-Oriented
  1 — Balanced
  2 — High-Spending
  3 — Debt-Heavy
  4 — Investment-Focused
  5 — Low-Liquidity

The model is trained on synthetic profiles that span the full feature space.
A user's features are derived from their actual live Digital Twin data.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import joblib
import numpy as np

logger = logging.getLogger(__name__)

_MODULE_DIR = Path(__file__).parent
_MODELS_DIR = _MODULE_DIR / "saved_models"
_CLUSTER_MODEL_PATH = _MODELS_DIR / "cluster_kmeans.joblib"
_CLUSTER_SCALER_PATH = _MODELS_DIR / "cluster_scaler.joblib"

# ---------------------------------------------------------------------------
# Cluster profile definitions
# ---------------------------------------------------------------------------

CLUSTER_PROFILES = [
    {
        "cluster_id": 0,
        "label": "Savings-Oriented",
        "description": "High savings rate, low discretionary spending, strong emergency fund. Disciplined financial behaviour with consistent surplus.",
        "typical_savings_rate": ">30%",
        "typical_income_range": "Any",
        "typical_expense_ratio": "<60% of income",
        "improvement_areas": ["Consider investing surplus rather than holding excess cash", "Review if emergency fund target is already met"],
    },
    {
        "cluster_id": 1,
        "label": "Balanced",
        "description": "Moderate savings rate, controlled debt, adequate emergency fund. Generally healthy financial position with room to optimise.",
        "typical_savings_rate": "15–30%",
        "typical_income_range": "Mid-to-high",
        "typical_expense_ratio": "60–75% of income",
        "improvement_areas": ["Increase savings rate by 5%", "Review discretionary categories for optimisation"],
    },
    {
        "cluster_id": 2,
        "label": "High-Spending",
        "description": "Expenses consume most of income. Savings rate is low or negative. Emergency fund is thin.",
        "typical_savings_rate": "<10%",
        "typical_income_range": "Any",
        "typical_expense_ratio": ">85% of income",
        "improvement_areas": ["Identify top 3 discretionary categories to reduce", "Build emergency fund before investing", "Set a monthly spending cap"],
    },
    {
        "cluster_id": 3,
        "label": "Debt-Heavy",
        "description": "High debt-to-income ratio and significant outstanding liabilities. Debt servicing consumes a large share of income.",
        "typical_savings_rate": "5–20%",
        "typical_income_range": "Any",
        "typical_expense_ratio": "High due to EMIs",
        "improvement_areas": ["Prioritise high-interest debt repayment", "Avoid new credit until DTI falls below 36%", "Review debt consolidation options"],
    },
    {
        "cluster_id": 4,
        "label": "Investment-Focused",
        "description": "Significant assets in investments, strong net worth relative to income. May have lower liquid cash.",
        "typical_savings_rate": "20–40%",
        "typical_income_range": "High",
        "typical_expense_ratio": "Moderate",
        "improvement_areas": ["Ensure liquid emergency fund remains adequate", "Review asset allocation for concentration risk"],
    },
    {
        "cluster_id": 5,
        "label": "Low-Liquidity",
        "description": "Low available cash despite potentially reasonable income. Assets may be illiquid or cash is fully committed.",
        "typical_savings_rate": "10–25%",
        "typical_income_range": "Any",
        "typical_expense_ratio": "Moderate",
        "improvement_areas": ["Build a dedicated liquid emergency fund", "Review committed expenses that lock up cash", "Avoid illiquid investments until liquidity improves"],
    },
]

N_CLUSTERS = len(CLUSTER_PROFILES)

FEATURE_NAMES = [
    "savings_rate_pct",
    "expense_ratio_pct",      # expenses / income * 100
    "dti_ratio_pct",
    "emergency_fund_months",
    "net_worth_to_income",    # net_worth / (income * 12) — annualised
    "num_active_liabilities",
]


# ---------------------------------------------------------------------------
# Synthetic training data
# ---------------------------------------------------------------------------

def _build_cluster_training_data() -> tuple[np.ndarray, np.ndarray]:
    """
    Generate synthetic training data.  SOURCE: Synthetic.
    Returns X (n_samples, 6) and y (n_samples,) cluster labels.
    """
    rng = np.random.default_rng(99)
    n_per = 300

    def _make(sr, er, dti, ef, nwi, nl, label):
        n = n_per
        return np.column_stack([
            rng.normal(sr[0], sr[1], n).clip(sr[2], sr[3]),
            rng.normal(er[0], er[1], n).clip(er[2], er[3]),
            rng.normal(dti[0], dti[1], n).clip(dti[2], dti[3]),
            rng.normal(ef[0], ef[1], n).clip(ef[2], ef[3]),
            rng.normal(nwi[0], nwi[1], n).clip(nwi[2], nwi[3]),
            rng.integers(nl[0], nl[1] + 1, n).astype(float),
        ]), np.full(n, label, dtype=int)

    # (mean, std, min, max)
    X0, y0 = _make([40, 8, 25, 80], [52, 8, 20, 70], [8, 4, 0, 20], [12, 4, 6, 30], [2.5, 0.8, 0.5, 8], [0, 1], 0)
    X1, y1 = _make([22, 5, 12, 35], [68, 6, 55, 82], [22, 6, 10, 38], [5, 2, 2, 10], [1.2, 0.5, 0.2, 3], [1, 3], 1)
    X2, y2 = _make([5, 5, -15, 12], [90, 7, 78, 110], [15, 6, 5, 30], [1.5, 1, 0, 4], [0.3, 0.3, -0.5, 1], [0, 2], 2)
    X3, y3 = _make([12, 5, 2, 25], [75, 8, 55, 95], [60, 15, 38, 120], [2, 1.5, 0, 5], [0.5, 0.4, -0.2, 1.5], [3, 7], 3)
    X4, y4 = _make([30, 6, 18, 48], [62, 6, 48, 80], [12, 5, 2, 25], [4, 2, 1, 10], [4.5, 1.2, 2, 10], [1, 3], 4)
    X5, y5 = _make([18, 5, 8, 30], [70, 7, 56, 88], [18, 6, 8, 35], [1.2, 0.8, 0, 2.5], [0.8, 0.4, 0, 2], [1, 4], 5)

    X = np.vstack([X0, X1, X2, X3, X4, X5])
    y = np.concatenate([y0, y1, y2, y3, y4, y5])
    return X, y


# ---------------------------------------------------------------------------
# Model training
# ---------------------------------------------------------------------------

def train_clustering_model(models_dir: Path | None = None) -> tuple[Any, Any, float | None]:
    """Train K-Means on synthetic data. Returns (kmeans, scaler, silhouette_score)."""
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score
    from sklearn.preprocessing import StandardScaler

    mdir = models_dir or _MODELS_DIR
    mdir.mkdir(parents=True, exist_ok=True)

    logger.info("Training K-Means clustering model (k=%d) …", N_CLUSTERS)
    X, y = _build_cluster_training_data()

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    km = KMeans(n_clusters=N_CLUSTERS, random_state=42, n_init=20, max_iter=500)
    km.fit(X_scaled)

    sil = float(silhouette_score(X_scaled, km.labels_))
    logger.info("K-Means silhouette score = %.4f", sil)

    # Map KMeans cluster IDs to our named profiles by centroid similarity
    # (The KMeans cluster IDs may not match our label IDs — we build a mapping)
    # We use the synthetic y labels to find the dominant named cluster per KMeans cluster
    pred_labels = km.predict(X_scaled)
    mapping: dict[int, int] = {}
    for km_id in range(N_CLUSTERS):
        mask = pred_labels == km_id
        if mask.sum() == 0:
            mapping[km_id] = km_id
            continue
        true_ids = y[mask]
        counts = np.bincount(true_ids, minlength=N_CLUSTERS)
        mapping[km_id] = int(np.argmax(counts))

    joblib.dump(km, mdir / "cluster_kmeans.joblib")
    joblib.dump(scaler, mdir / "cluster_scaler.joblib")
    joblib.dump(mapping, mdir / "cluster_mapping.joblib")
    logger.info("Clustering model saved → %s", mdir)
    return km, scaler, sil


# ---------------------------------------------------------------------------
# Lazy singletons
# ---------------------------------------------------------------------------

_km_model = None
_km_scaler = None
_km_mapping: dict[int, int] | None = None


def _get_cluster_model(models_dir: Path | None = None):
    global _km_model, _km_scaler, _km_mapping  # noqa: PLW0603
    mdir = models_dir or _MODELS_DIR
    if _km_model is None:
        p_model = mdir / "cluster_kmeans.joblib"
        p_scaler = mdir / "cluster_scaler.joblib"
        p_map = mdir / "cluster_mapping.joblib"
        if p_model.exists() and p_scaler.exists() and p_map.exists():
            _km_model = joblib.load(p_model)
            _km_scaler = joblib.load(p_scaler)
            _km_mapping = joblib.load(p_map)
            logger.info("Clustering model loaded from %s", mdir)
        else:
            _km_model, _km_scaler, _ = train_clustering_model(mdir)
            p_map = mdir / "cluster_mapping.joblib"
            _km_mapping = joblib.load(p_map)
    return _km_model, _km_scaler, _km_mapping


# ---------------------------------------------------------------------------
# Inference
# ---------------------------------------------------------------------------

@dataclass
class ClusteringPrediction:
    cluster_id: int
    label: str
    description: str
    improvement_areas: list[str]
    silhouette_score: float | None
    all_profiles: list[dict]
    input_features: dict[str, float]
    model_version: str = "kmeans-v1-synthetic"
    data_note: str = "Cluster model trained on clearly-labelled synthetic financial profiles."


def predict_cluster(
    savings_rate_pct: float,
    expense_ratio_pct: float,
    dti_ratio_pct: float,
    emergency_fund_months: float,
    net_worth_to_income: float,
    num_active_liabilities: int,
    models_dir: Path | None = None,
) -> ClusteringPrediction:
    km, scaler, mapping = _get_cluster_model(models_dir)

    x = np.array([[
        savings_rate_pct,
        expense_ratio_pct,
        dti_ratio_pct,
        emergency_fund_months,
        net_worth_to_income,
        float(num_active_liabilities),
    ]])
    x_scaled = scaler.transform(x)
    raw_cluster_id = int(km.predict(x_scaled)[0])
    named_cluster_id = mapping.get(raw_cluster_id, raw_cluster_id)

    # Silhouette of this single point vs training distribution
    sil_score = None
    try:
        from sklearn.metrics import silhouette_samples
        X_train, _ = _build_cluster_training_data()
        X_train_scaled = scaler.transform(X_train)
        X_all = np.vstack([X_train_scaled, x_scaled])
        labels_all = np.append(km.predict(X_train_scaled), raw_cluster_id)
        if len(np.unique(labels_all)) >= 2:
            sil_vals = silhouette_samples(X_all, labels_all)
            sil_score = round(float(sil_vals[-1]), 4)
    except Exception:
        pass

    profile = CLUSTER_PROFILES[named_cluster_id]

    return ClusteringPrediction(
        cluster_id=named_cluster_id,
        label=profile["label"],
        description=profile["description"],
        improvement_areas=profile["improvement_areas"],
        silhouette_score=sil_score,
        all_profiles=CLUSTER_PROFILES,
        input_features={
            "savings_rate_pct": round(savings_rate_pct, 2),
            "expense_ratio_pct": round(expense_ratio_pct, 2),
            "dti_ratio_pct": round(dti_ratio_pct, 2),
            "emergency_fund_months": round(emergency_fund_months, 2),
            "net_worth_to_income": round(net_worth_to_income, 4),
            "num_active_liabilities": float(num_active_liabilities),
        },
    )
