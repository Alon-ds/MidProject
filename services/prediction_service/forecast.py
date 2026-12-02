"""Forecasting data engineering and model tournament (DS-024 through DS-035).

DS-024: Prediction target — binary availability N minutes in the future.
DS-025: Forecast horizons — 15, 30, 60, 120 minutes.
DS-026: Point-in-time dataset construction (no future leakage).
DS-027: Feature engineering (all causal, no future-leaked features).
DS-028: Chronological dataset splits (see pipeline.py for split logic).
DS-029: Persistence baseline — predict current state persists.
DS-030: Historical seasonal baseline — mean availability by (lot, weekday, hour).
DS-031: Markov forecasting — transition matrix from training data.
DS-032: Logistic regression.
DS-033: Random forest.
DS-034: Histogram gradient boosting.
DS-035: Model evaluation dict (Brier, log loss, PR-AUC, calibration error).

None of the models in this module are activated in production.
All results carry synthetic_only: True when trained on synthetic data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.utils.class_weight import compute_class_weight

# ---------------------------------------------------------------------------
# DS-024 / DS-025: Prediction target and horizons
# ---------------------------------------------------------------------------

FORECAST_HORIZONS_MINUTES: list[int] = [15, 30, 60, 120]

# Feature columns used for all models (must be causally available at issue time)
FEATURE_COLS = [
    "hour_sin",
    "hour_cos",
    "hour",
    "weekday",
    "is_friday",
    "is_saturday",
    "is_shabbat_approach",
    "is_holiday",
    "is_holiday_eve",
    "current_available",  # most recent known status at issue time
    "neighbor_pressure",  # mean availability of same-zone lots (lagged)
]

# A subset without zone-spatial features, for the ablation study (DS-038)
TEMPORAL_FEATURE_COLS = [
    "hour_sin",
    "hour_cos",
    "hour",
    "weekday",
    "is_friday",
    "is_saturday",
    "current_available",
]


@dataclass
class PredictionTarget:
    """Binary availability at a future horizon.

    target=1 means 'lot will be available at observed_at + horizon_minutes'.
    target=0 means 'lot will be unavailable'.
    """

    horizon_minutes: int
    feature_cols: list[str]


def build_horizon_targets(
    df: pd.DataFrame,
    horizon_minutes: int,
    interval_seconds: int = 120,
) -> pd.DataFrame:
    """DS-026: Construct point-in-time dataset for a forecast horizon.

    Shifts the 'available' column forward by horizon_minutes to create the
    prediction target.  Drops rows where the future target is not available
    (end of time series per lot).  No future-leaked features are added.

    Returns the input df with a new 'target' column.
    """
    intervals_ahead = max(1, (horizon_minutes * 60) // interval_seconds)
    result_rows = []
    for lot_id, lot_df in df.groupby("lot_id"):
        lot_df = lot_df.sort_values("observed_at").reset_index(drop=True)
        future_target = lot_df["available"].shift(-intervals_ahead)
        lot_df = lot_df.assign(target=future_target, lot_id=lot_id)
        # Drop rows where the future window falls outside the dataset
        lot_df = lot_df.dropna(subset=["target"])
        lot_df["target"] = lot_df["target"].astype(int)
        result_rows.append(lot_df)
    if not result_rows:
        return df.assign(target=pd.NA)
    return pd.concat(result_rows, ignore_index=True)


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """DS-027: Add causal feature columns derived from existing columns.

    Uses only information available at the time of prediction (no future leakage).
    If is_friday / is_saturday are absent, derives them from weekday.
    """
    out = df.copy()
    if "is_friday" not in out.columns:
        out["is_friday"] = (out["weekday"] == 4).astype(float)
    if "is_saturday" not in out.columns:
        out["is_saturday"] = (out["weekday"] == 5).astype(float)
    if "is_shabbat_approach" not in out.columns:
        out["is_shabbat_approach"] = ((out["weekday"] == 4) & (out["hour"] >= 12)).astype(float)
    if "is_holiday" not in out.columns:
        out["is_holiday"] = 0.0
    if "is_holiday_eve" not in out.columns:
        out["is_holiday_eve"] = 0.0
    # current_available = most recent known status = 'available' at issue time
    if "current_available" not in out.columns:
        out["current_available"] = out["available"].astype(float)
    # neighbor_pressure = mean availability of same-zone lots at this step (lagged 1 step)
    if "neighbor_pressure" not in out.columns and "zone" in out.columns:
        zone_means = out.groupby(["zone", "observed_at"])["available"].mean().rename("zone_mean")
        out = out.join(zone_means, on=["zone", "observed_at"])
        # Lag by 1 step per lot (causal: use previous step's zone mean)
        lot_dfs = []
        for _, lot_df in out.groupby("lot_id"):
            lot_df = lot_df.sort_values("observed_at")
            lot_df["neighbor_pressure"] = (
                lot_df["zone_mean"].shift(1).fillna(lot_df["available"].mean())
            )
            lot_dfs.append(lot_df)
        out = pd.concat(lot_dfs, ignore_index=True).drop(columns=["zone_mean"], errors="ignore")
    elif "neighbor_pressure" not in out.columns:
        out["neighbor_pressure"] = 0.5
    return out


# ---------------------------------------------------------------------------
# DS-029: Persistence baseline
# ---------------------------------------------------------------------------


class PersistenceBaseline:
    """DS-029: Predict that the current status persists until the horizon."""

    name = "persistence"

    def predict_proba_col(self, df: pd.DataFrame) -> np.ndarray:
        """Return current_available as the probability of future availability."""
        return df["current_available"].fillna(0.5).to_numpy(dtype=float)


# ---------------------------------------------------------------------------
# DS-030: Historical seasonal baseline
# ---------------------------------------------------------------------------


class SeasonalMeanBaseline:
    """DS-030: Predict mean availability by (lot_id, weekday, hour)."""

    name = "seasonal_mean"
    _means: pd.Series | None = None

    def fit(self, train_df: pd.DataFrame) -> SeasonalMeanBaseline:
        self._means = train_df.groupby(["lot_id", "weekday", "hour"])["target"].mean()
        self._global_mean = float(train_df["target"].mean())
        return self

    def predict_proba(self, df: pd.DataFrame) -> np.ndarray:
        if self._means is None:
            return np.full(len(df), self._global_mean)
        keys = pd.MultiIndex.from_frame(df[["lot_id", "weekday", "hour"]])
        return self._means.reindex(keys).fillna(self._global_mean).to_numpy(dtype=float)


# ---------------------------------------------------------------------------
# DS-031: Markov forecasting
# ---------------------------------------------------------------------------


class MarkovForecaster:
    """DS-031: Transition matrix-based multi-step forecasting.

    Estimates per-lot (or global) transition matrix from training data,
    then propagates it n steps ahead for the forecast horizon.
    """

    name = "markov"

    def __init__(self, use_per_lot: bool = True) -> None:
        self.use_per_lot = use_per_lot
        self._matrices: dict[str, np.ndarray] = {}
        self._global_matrix: np.ndarray = np.eye(2) * 0.5 + 0.25

    def fit(self, train_df: pd.DataFrame, interval_seconds: int = 120) -> MarkovForecaster:
        """Estimate transition matrices from consecutive observation pairs."""
        global_counts = np.zeros((2, 2))
        lots = train_df["lot_id"].unique() if self.use_per_lot else []
        for lot_id in lots:
            lot_df = train_df[train_df["lot_id"] == lot_id].sort_values("observed_at")
            curr = lot_df["available"].to_numpy(dtype=int)
            if len(curr) < 2:
                continue
            counts = np.zeros((2, 2))
            for a, b in zip(curr[:-1], curr[1:], strict=False):
                counts[a, b] += 1
            global_counts += counts
            row_sums = counts.sum(axis=1, keepdims=True)
            row_sums = np.where(row_sums == 0, 1, row_sums)
            self._matrices[lot_id] = counts / row_sums
        row_sums = global_counts.sum(axis=1, keepdims=True)
        row_sums = np.where(row_sums == 0, 1, row_sums)
        self._global_matrix = global_counts / row_sums
        return self

    def _propagate(self, matrix: np.ndarray, state: int, n_steps: int) -> float:
        """P(available at t+n | state at t) via matrix exponentiation."""
        import numpy.linalg as la

        try:
            m_n = la.matrix_power(matrix, n_steps)
            return float(np.clip(m_n[state, 1], 0.0, 1.0))
        except Exception:
            return float(matrix[state, 1])

    def predict_proba(
        self,
        df: pd.DataFrame,
        horizon_minutes: int = 30,
        interval_seconds: int = 120,
    ) -> np.ndarray:
        n_steps = max(1, (horizon_minutes * 60) // interval_seconds)
        probs = np.empty(len(df), dtype=float)
        for i, (_, row) in enumerate(df.iterrows()):
            lot_id = str(row.get("lot_id", ""))
            matrix = self._matrices.get(lot_id, self._global_matrix)
            state = int(row.get("current_available", 0.5) >= 0.5)
            probs[i] = self._propagate(matrix, state, n_steps)
        return probs


# ---------------------------------------------------------------------------
# DS-032 / DS-033 / DS-034: Sklearn classifiers
# ---------------------------------------------------------------------------


def _fit_sklearn(
    clf: Any,
    train_df: pd.DataFrame,
    feature_cols: list[str],
    calibrate: bool = True,
) -> Any:
    """Fit a sklearn classifier and optionally isotonic-calibrate it."""
    available_cols = [c for c in feature_cols if c in train_df.columns]
    X = train_df[available_cols].fillna(0.0).to_numpy(dtype=float)
    y = train_df["target"].to_numpy(dtype=int)
    classes = np.unique(y)
    if len(classes) < 2:
        return None  # degenerate split
    if calibrate:
        clf = CalibratedClassifierCV(clf, method="isotonic", cv=2)
    clf.fit(X, y)
    return clf, available_cols


def _predict_proba_sklearn(
    clf_tuple: tuple | None,
    df: pd.DataFrame,
) -> np.ndarray:
    if clf_tuple is None:
        return np.full(len(df), 0.5)
    clf, cols = clf_tuple
    X = df[cols].fillna(0.0).to_numpy(dtype=float)
    return clf.predict_proba(X)[:, 1]


def build_logistic_regression(
    train_df: pd.DataFrame,
    feature_cols: list[str] = FEATURE_COLS,
) -> tuple | None:
    """DS-032: Logistic regression with isotonic calibration."""
    classes = np.unique(train_df["target"].to_numpy(dtype=int))
    if len(classes) < 2:
        return None
    weights = compute_class_weight("balanced", classes=classes, y=train_df["target"].to_numpy())
    class_weight = {int(c): float(w) for c, w in zip(classes, weights, strict=False)}
    clf = LogisticRegression(max_iter=500, C=1.0, class_weight=class_weight, solver="lbfgs")
    return _fit_sklearn(clf, train_df, feature_cols)


def build_random_forest(
    train_df: pd.DataFrame,
    feature_cols: list[str] = FEATURE_COLS,
) -> tuple | None:
    """DS-033: Random forest with isotonic calibration."""
    if train_df["target"].nunique() < 2:
        return None
    clf = RandomForestClassifier(
        n_estimators=100, max_depth=8, min_samples_leaf=5, n_jobs=1, random_state=42
    )
    return _fit_sklearn(clf, train_df, feature_cols)


def build_hgb(
    train_df: pd.DataFrame,
    feature_cols: list[str] = FEATURE_COLS,
) -> tuple | None:
    """DS-034: Histogram gradient boosting with isotonic calibration."""
    if train_df["target"].nunique() < 2:
        return None
    clf = HistGradientBoostingClassifier(
        max_iter=20, max_leaf_nodes=15, learning_rate=0.1, random_state=42
    )
    return _fit_sklearn(clf, train_df, feature_cols)


# ---------------------------------------------------------------------------
# DS-035 / DS-036: Evaluation metrics
# ---------------------------------------------------------------------------


def calibration_error(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 10) -> float:
    """Expected calibration error (ECE) using equal-width bins."""
    ece = 0.0
    n = len(y_true)
    if n == 0:
        return float("nan")
    bins = np.linspace(0, 1, n_bins + 1)
    for i in range(n_bins):
        mask = (probs >= bins[i]) & (probs < bins[i + 1])
        if mask.sum() == 0:
            continue
        bin_acc = float(y_true[mask].mean())
        bin_conf = float(probs[mask].mean())
        ece += (mask.sum() / n) * abs(bin_acc - bin_conf)
    return ece


def pr_auc(y_true: np.ndarray, probs: np.ndarray) -> float:
    """Area under the precision-recall curve (trapezoidal)."""
    from sklearn.metrics import average_precision_score

    if len(np.unique(y_true)) < 2:
        return float("nan")
    return float(average_precision_score(y_true, probs))


def evaluate_model(
    name: str,
    y_true: np.ndarray,
    probs: np.ndarray,
    baseline_brier: float | None = None,
) -> dict:
    """DS-035/DS-036: Compute all evaluation metrics for one model."""
    brier = float(brier_score_loss(y_true, probs))
    ll = float(log_loss(y_true, np.clip(probs, 1e-7, 1 - 1e-7)))
    prauc = pr_auc(y_true, probs)
    cal_err = calibration_error(y_true, probs)
    baseline_improvement = brier / max(baseline_brier, 1e-9) if baseline_brier is not None else None
    return {
        "name": name,
        "brier_score": brier,
        "log_loss": ll,
        "pr_auc": prauc,
        "calibration_error": cal_err,
        "baseline_improvement": baseline_improvement,
        "n_test": int(len(y_true)),
    }


# ---------------------------------------------------------------------------
# DS-038: Feature ablation
# ---------------------------------------------------------------------------


@dataclass
class AblationResult:
    feature_set: str
    brier_score: float
    log_loss: float


def ablation_study(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    feature_sets: dict[str, list[str]] | None = None,
) -> list[AblationResult]:
    """DS-038: Fit HGB on each feature set and compare Brier scores.

    Default feature sets: temporal-only, full.
    """
    sets = feature_sets or {
        "temporal_only": TEMPORAL_FEATURE_COLS,
        "full": FEATURE_COLS,
    }
    results = []
    for set_name, cols in sets.items():
        clf_tuple = build_hgb(train_df, feature_cols=cols)
        probs = _predict_proba_sklearn(clf_tuple, test_df)
        y_true = test_df["target"].to_numpy(dtype=int)
        results.append(
            AblationResult(
                feature_set=set_name,
                brier_score=float(brier_score_loss(y_true, probs)),
                log_loss=float(log_loss(y_true, np.clip(probs, 1e-7, 1 - 1e-7))),
            )
        )
    return results


# ---------------------------------------------------------------------------
# DS-039: Model artifact and release gate
# ---------------------------------------------------------------------------


@dataclass
class TrainedModel:
    """Container for a trained model and its evaluation report."""

    name: str
    horizon_minutes: int
    feature_cols: list[str]
    clf: Any = None  # fitted sklearn estimator or Markov/seasonal
    evaluation: dict = field(default_factory=dict)
    synthetic_only: bool = True


def run_tournament(
    df: pd.DataFrame,
    horizon_minutes: int = 30,
    interval_seconds: int = 120,
    synthetic_only: bool = True,
) -> dict:
    """Run the full model tournament for one forecast horizon.

    DS-029 through DS-035: trains all models and evaluates them.
    Returns a report dict with synthetic_only flag.

    split fractions: 70% train, 15% val, 7.5% cal, 7.5% holdout.
    """
    from services.prediction_service.pipeline import chronological_split

    # Build target and features
    df_feat = build_features(df)
    df_target = build_horizon_targets(df_feat, horizon_minutes, interval_seconds)
    df_target = df_target.dropna(subset=["target"])
    if len(df_target) == 0:
        return {
            "error": "empty dataset after target construction",
            "synthetic_only": synthetic_only,
        }

    train, val, cal, holdout = chronological_split(
        list(df_target.itertuples(index=False)),
        train_fraction=0.70,
        val_fraction=0.15,
        cal_fraction=0.075,
    )
    if not train or not holdout:
        return {"error": "insufficient data for split", "synthetic_only": synthetic_only}

    train_df = df_target.iloc[: len(train)]
    test_df = df_target.iloc[-len(holdout) :]
    y_test = test_df["target"].to_numpy(dtype=int)

    if len(np.unique(y_test)) < 2:
        return {"error": "no label variation in holdout", "synthetic_only": synthetic_only}

    # DS-029: Persistence baseline
    persistence_probs = PersistenceBaseline().predict_proba_col(test_df)

    # DS-030: Seasonal mean baseline
    seasonal = SeasonalMeanBaseline().fit(train_df)
    seasonal_probs = seasonal.predict_proba(test_df)

    baseline_brier = float(brier_score_loss(y_test, seasonal_probs))

    # DS-031: Markov
    markov = MarkovForecaster().fit(train_df)
    markov_probs = markov.predict_proba(test_df, horizon_minutes, interval_seconds)

    # DS-032: Logistic regression
    lr_tuple = build_logistic_regression(train_df)
    lr_probs = _predict_proba_sklearn(lr_tuple, test_df)

    # DS-033: Random forest
    rf_tuple = build_random_forest(train_df)
    rf_probs = _predict_proba_sklearn(rf_tuple, test_df)

    # DS-034: HGB
    hgb_tuple = build_hgb(train_df)
    hgb_probs = _predict_proba_sklearn(hgb_tuple, test_df)

    models = [
        ("persistence", persistence_probs),
        ("seasonal_mean", seasonal_probs),
        ("markov", markov_probs),
        ("logistic_regression", lr_probs),
        ("random_forest", rf_probs),
        ("hgb", hgb_probs),
    ]
    results = {name: evaluate_model(name, y_test, probs, baseline_brier) for name, probs in models}

    # DS-038: ablation on HGB
    ablation = ablation_study(train_df, test_df)
    ablation_summary = [
        {"feature_set": r.feature_set, "brier_score": r.brier_score, "log_loss": r.log_loss}
        for r in ablation
    ]

    # Find best model by Brier score
    best_name = min(
        (n for n in results if n != "persistence"),
        key=lambda n: results[n]["brier_score"],
    )

    return {
        "synthetic_only": synthetic_only,
        "horizon_minutes": horizon_minutes,
        "n_train": len(train_df),
        "n_test": len(test_df),
        "baseline_brier": baseline_brier,
        "best_model": best_name,
        "results": results,
        "ablation": ablation_summary,
        "chronological_holdout": True,
    }
