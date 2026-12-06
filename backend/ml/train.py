import hashlib
import json
import logging
import pickle

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from backend.config import settings
from backend.ml.features import course_codes_through_cutoff, load_feature_spec

logger = logging.getLogger(__name__)

DATASET = settings.DATASET_PATH


def _course_columns(cutoff: int, df: pd.DataFrame) -> list[str]:
    courses = course_codes_through_cutoff(cutoff, load_feature_spec())
    missing_columns = [course for course in courses if course not in df.columns]
    if missing_columns:
        raise ValueError(f"Dataset is missing catalog course columns: {missing_columns}")
    return courses


def _feature_frame(df: pd.DataFrame, cutoff: int) -> tuple[np.ndarray, list[str]]:
    courses = _course_columns(cutoff, df)
    grades = df[courses].astype(float)
    missing = grades.isna().astype(float)
    gpa_to_date = grades.mean(axis=1)
    failed_count = (grades.lt(1.0) & grades.notna()).sum(axis=1)
    missing_count = missing.sum(axis=1)
    semester_one = [c for c in courses if c.endswith("_1")]
    semester_now = [c for c in courses if c.endswith(f"_{cutoff}")]
    if semester_one and semester_now:
        trend = grades[semester_now].mean(axis=1) - grades[semester_one].mean(axis=1)
    else:
        trend = pd.Series(np.nan, index=df.index)
    derived = pd.DataFrame({
        "gpa_to_date": gpa_to_date,
        "failed_count": failed_count,
        "missing_count": missing_count,
        "trend": trend,
        "cutoff_i": cutoff,
        "missing_semesters_m": 8 - cutoff,
    })
    matrix = pd.concat([grades, missing.add_suffix("_missing"), derived], axis=1)
    return matrix.to_numpy(dtype=float), matrix.columns.tolist()


def train() -> dict:
    if not DATASET.exists():
        raise FileNotFoundError(f"Canonical coded dataset not found: {DATASET}")
    df = pd.read_excel(DATASET).drop_duplicates().reset_index(drop=True)
    y = df["GPA"].to_numpy(dtype=float)
    cutoff_models = {}
    metrics = {}
    confidence_values = []
    residual_by_m = {}

    indices = np.arange(len(df))
    train_val_idx, test_idx = train_test_split(indices, test_size=0.15, random_state=42)
    train_idx, val_idx = train_test_split(train_val_idx, test_size=0.1764705882, random_state=42)

    for cutoff in range(1, 8):
        X, feature_names = _feature_frame(df, cutoff)
        X_train = X[train_idx]
        X_val = X[val_idx]
        X_test = X[test_idx]
        imputer = SimpleImputer(strategy="mean")
        X_train = imputer.fit_transform(X_train)
        X_val = imputer.transform(X_val)
        X_test = imputer.transform(X_test)

        model = LGBMRegressor(
            n_estimators=200,
            learning_rate=0.05,
            max_depth=6,
            num_leaves=31,
            random_state=42,
            device="cpu",
            verbosity=-1,
            n_jobs=-1,
        )
        model.fit(X_train, y[train_idx])

        val_pred = model.predict(X_val)
        test_pred = model.predict(X_test)
        mae = mean_absolute_error(y[val_idx], val_pred)
        rmse = float(np.sqrt(mean_squared_error(y[val_idx], val_pred)))
        r2 = r2_score(y[val_idx], val_pred)
        test_mae = mean_absolute_error(y[test_idx], test_pred)
        test_rmse = float(np.sqrt(mean_squared_error(y[test_idx], test_pred)))
        test_r2 = r2_score(y[test_idx], test_pred)

        scaler = StandardScaler()
        knn_train_scaled = scaler.fit_transform(X_train)
        knn = NearestNeighbors(n_neighbors=min(settings.KNN_K, len(X_train)), metric="euclidean")
        knn.fit(knn_train_scaled)

        confidence = float(np.clip(100 * r2, 0, 100))
        confidence_values.append(confidence)
        residual_by_m[8 - cutoff] = float(np.percentile(np.abs(y[val_idx] - val_pred), 90) * 25)

        cutoff_models[str(cutoff)] = {
            "model": model,
            "imputer": imputer,
            "knn_scaler": scaler,
            "knn_model": knn,
            "historical_features": X_train,
            "historical_gpas": y[train_idx],
            "feature_names": feature_names,
        }
        metrics[str(cutoff)] = {
            "validation": {"mae": mae, "rmse": rmse, "r2": r2},
            "test": {"mae": test_mae, "rmse": test_rmse, "r2": test_r2},
        }

    monotonic = []
    running = 0.0
    for confidence in confidence_values:
        running = max(running, confidence)
        monotonic.append(round(running, 2))
    confidence_by_cutoff = {str(i): monotonic[i - 1] for i in range(1, 8)}
    penalty_by_m = {str(m): round(residual_by_m[m], 2) for m in sorted(residual_by_m)}
    dataset_hash = hashlib.sha256(DATASET.read_bytes()).hexdigest()
    model_version = "v2-20261206"
    artifacts = {
        "format": "v2_cutoff",
        "model_version": model_version,
        "metadata": {
            "model_id": "lgbm_knn_v2",
            "algorithm": ["LightGBM", "KNN"],
            "status": "provisional",
            "feature_version": "v2_cutoff",
            "dataset_hash": f"sha256:{dataset_hash}",
            "cutoffs_supported": list(range(1, 8)),
        },
        "cutoff_models": cutoff_models,
        "calibration": {
            "confidence_by_cutoff": confidence_by_cutoff,
            "penalty_by_m": penalty_by_m,
            "method": "validation residual p90 converted to percentage points",
        },
        "metrics": metrics,
    }

    settings.MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(settings.MODEL_PATH, "wb") as handle:
        pickle.dump(artifacts, handle)

    registry = {
        "production_model_id": "lgbm_knn_v2",
        "models": [{
            "model_id": "lgbm_knn_v2",
            "display_name": "LightGBM + KNN V2",
            "artifact": "data/model_artifacts.pkl",
            "algorithm": ["LightGBM", "KNN"],
            "status": "provisional",
            "dataset_hash": f"sha256:{dataset_hash}",
            "feature_version": "v2_cutoff",
            "cutoffs_supported": list(range(1, 8)),
            "calibration": artifacts["calibration"],
            "metrics": metrics,
        }],
    }
    (settings.BASE_DIR / "data" / "model_registry.json").write_text(
        json.dumps(registry, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    logger.info("V2 artifacts saved to %s", settings.MODEL_PATH)
    return artifacts


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    train()
