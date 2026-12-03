"""Probability models, validation metrics and interpretable ablation."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from .cohort import STRUCTURED


@dataclass
class CalibratedLogistic:
    estimator: Pipeline
    calibrator: LogisticRegression

    def predict(self, data: pd.DataFrame) -> np.ndarray:
        linear = self.estimator.decision_function(data).reshape(-1, 1)
        return self.calibrator.predict_proba(linear)[:, 1]


def fit_model(fit: pd.DataFrame, calibration: pd.DataFrame, include_text: bool) -> CalibratedLogistic:
    numeric = make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler())
    features = [("structured", numeric, list(STRUCTURED))]
    if include_text:
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=15, max_features=3_000, stop_words="english")
        features.append(("narrative", vectorizer, "text"))
    estimator = make_pipeline(
        ColumnTransformer(features, sparse_threshold=0.95),
        LogisticRegression(C=0.1, max_iter=500, random_state=1729),
    )
    estimator.fit(fit, fit["y"])
    if estimator[-1].n_iter_[0] >= estimator[-1].max_iter:
        raise RuntimeError("Base logistic model did not converge")
    linear = estimator.decision_function(calibration).reshape(-1, 1)
    calibrator = LogisticRegression(C=100, max_iter=500).fit(linear, calibration["y"])
    if calibrator.coef_[0, 0] <= 0:
        raise ValueError("Calibration reversed model ranking")
    return CalibratedLogistic(estimator, calibrator)


def diagnostics(y: np.ndarray, predictions: np.ndarray) -> dict:
    return {
        "average_precision": float(average_precision_score(y, predictions)),
        "roc_auc": float(roc_auc_score(y, predictions)),
        "brier": float(brier_score_loss(y, predictions)),
        "observed_rate": float(y.mean()),
        "mean_prediction": float(predictions.mean()),
    }


def reliability(y: np.ndarray, probabilities: np.ndarray) -> list[dict]:
    cuts = [0, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 1.01]
    indices = np.digitize(probabilities, cuts[1:-1])
    return [
        {
            "lower": cuts[index],
            "upper": min(1.0, cuts[index + 1]),
            "n": int(mask.sum()),
            "predicted": float(probabilities[mask].mean()),
            "observed": float(y[mask].mean()),
        }
        for index in range(len(cuts) - 1)
        if (mask := indices == index).any()
    ]


def calibration_coefficients(model: CalibratedLogistic) -> dict:
    return {"intercept": float(model.calibrator.intercept_[0]), "slope": float(model.calibrator.coef_[0, 0])}


def coefficients(model: CalibratedLogistic) -> list[dict]:
    """Structured coefficients only. Free-text vocabulary is never exported."""
    transform = model.estimator[0]
    fields = transform.named_transformers_["structured"].get_feature_names_out(list(STRUCTURED))
    weights = model.estimator[-1].coef_[0]
    return [{"feature": field, "weight": float(weight)} for field, weight in zip(fields, weights, strict=False)]
