from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from scipy.special import ndtr
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsRegressor, NearestNeighbors
from sklearn.preprocessing import StandardScaler

from backend.config import settings
from backend.ml.train import DATASET, _feature_frame


TARGET_GRID = np.round(np.arange(2.0, 3.4001, 0.2), 2)
MODEL_IDS = ("H1", "S1", "S2", "S3", "S4", "H2", "H3")
MAX_GPA = 3.480769231


def _probability_metrics(probabilities: np.ndarray, actual: np.ndarray) -> dict:
    labels = actual[:, None] >= TARGET_GRID[None, :]
    values = np.clip(probabilities, 1e-6, 1 - 1e-6)
    flat_labels = labels.astype(float).ravel()
    flat_values = values.ravel()
    bins = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    for lower, upper in zip(bins[:-1], bins[1:]):
        mask = (flat_values >= lower) & (flat_values < upper if upper < 1 else flat_values <= upper)
        if mask.any():
            ece += mask.mean() * abs(flat_values[mask].mean() - flat_labels[mask].mean())
    aucs = [
        roc_auc_score(labels[:, index], values[:, index])
        for index in range(len(TARGET_GRID))
        if np.unique(labels[:, index]).size == 2
    ]
    return {
        "brier": float(np.mean((values - labels) ** 2)),
        "log_loss": float(-np.mean(
            labels * np.log(values) + (1 - labels) * np.log(1 - values)
        )),
        "ece": float(ece),
        "auc": float(np.mean(aucs)) if aucs else None,
    }


def _knn_probabilities(
    neighbors: np.ndarray,
    y_train: np.ndarray,
) -> np.ndarray:
    neighbor_gpas = y_train[neighbors]
    return (neighbor_gpas[:, :, None] >= TARGET_GRID[None, None, :]).mean(axis=1)


def _forest_leaf_probabilities(
    forest: RandomForestRegressor,
    X_train: np.ndarray,
    X_test: np.ndarray,
    y_train: np.ndarray,
) -> np.ndarray:
    probabilities = np.zeros((len(X_test), len(TARGET_GRID)), dtype=float)
    for tree in forest.estimators_:
        train_leaves = tree.apply(X_train)
        test_leaves = tree.apply(X_test)
        for leaf in np.unique(test_leaves):
            test_rows = np.flatnonzero(test_leaves == leaf)
            train_rows = np.flatnonzero(train_leaves == leaf)
            if len(train_rows):
                probabilities[test_rows] += (
                    y_train[train_rows, None] >= TARGET_GRID[None, :]
                ).mean(axis=0)
    return probabilities / len(forest.estimators_)


def _normal_residual_probabilities(
    predictions: np.ndarray,
    validation_residuals: np.ndarray,
) -> np.ndarray:
    sigma = max(float(np.std(validation_residuals, ddof=1)), 0.05)
    z = (predictions[:, None] - TARGET_GRID[None, :]) / sigma
    return ndtr(z)


def _make_splits(row_count: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    indices = np.arange(row_count)
    train_val, test = train_test_split(indices, test_size=0.15, random_state=42)
    train, validation = train_test_split(
        train_val, test_size=0.1764705882, random_state=42
    )
    return train, validation, test


def run_model_selection(output_dir: Path | None = None) -> dict:
    dataset = Path(DATASET)
    if not dataset.exists():
        raise FileNotFoundError(f"Canonical coded dataset not found: {dataset}")
    frame = pd.read_excel(dataset).drop_duplicates().reset_index(drop=True)
    target = frame["GPA"].to_numpy(dtype=float)
    train_indices, validation_indices, test_indices = _make_splits(len(frame))
    output_dir = output_dir or settings.BASE_DIR / "data" / "experiments" / "model_selection_v2"
    output_dir.mkdir(parents=True, exist_ok=True)

    metrics: dict[str, dict] = {model_id: {} for model_id in MODEL_IDS}
    prediction_rows: list[dict] = []
    elapsed_by_model = {model_id: 0.0 for model_id in MODEL_IDS}

    for cutoff in range(1, 8):
        raw_features, _ = _feature_frame(frame, cutoff)
        imputer = SimpleImputer(strategy="mean")
        X_train = imputer.fit_transform(raw_features[train_indices])
        X_validation = imputer.transform(raw_features[validation_indices])
        X_test = imputer.transform(raw_features[test_indices])
        y_train = target[train_indices]
        y_validation = target[validation_indices]
        y_test = target[test_indices]

        lgbm = LGBMRegressor(
            n_estimators=200,
            learning_rate=0.05,
            max_depth=6,
            num_leaves=31,
            random_state=42,
            device="cpu",
            verbosity=-1,
            n_jobs=-1,
        )
        forest = RandomForestRegressor(
            n_estimators=200,
            min_samples_leaf=2,
            random_state=42,
            n_jobs=-1,
        )
        hist = HistGradientBoostingRegressor(max_iter=200, random_state=42)
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_validation_scaled = scaler.transform(X_validation)
        X_test_scaled = scaler.transform(X_test)
        knn = KNeighborsRegressor(
            n_neighbors=min(settings.KNN_K, len(X_train)),
            weights="distance",
        )
        models = {
            "lgbm": lgbm,
            "forest": forest,
            "hist": hist,
            "knn": knn,
        }
        inputs = {
            "lgbm": (X_train, y_train),
            "forest": (X_train, y_train),
            "hist": (X_train, y_train),
            "knn": (X_train_scaled, y_train),
        }
        for name, model in models.items():
            started = time.perf_counter()
            model.fit(*inputs[name])
            fit_time = time.perf_counter() - started
            for candidate in MODEL_IDS:
                if candidate == "H1" and name == "lgbm":
                    elapsed_by_model[candidate] += fit_time
                elif candidate == "S1" and name == "lgbm":
                    elapsed_by_model[candidate] += fit_time
                elif candidate == "S2" and name == "forest":
                    elapsed_by_model[candidate] += fit_time
                elif candidate == "S3" and name == "knn":
                    elapsed_by_model[candidate] += fit_time
                elif candidate == "S4" and name == "hist":
                    elapsed_by_model[candidate] += fit_time
                elif candidate == "H2" and name in {"lgbm", "knn"}:
                    elapsed_by_model[candidate] += fit_time
                elif candidate == "H3" and name in {"lgbm", "forest"}:
                    elapsed_by_model[candidate] += fit_time

        lgbm_val = np.clip(lgbm.predict(X_validation), 0, MAX_GPA)
        forest_val = np.clip(forest.predict(X_validation), 0, MAX_GPA)
        hist_val = np.clip(hist.predict(X_validation), 0, MAX_GPA)
        knn_val = np.clip(knn.predict(X_validation_scaled), 0, MAX_GPA)
        lgbm_test = np.clip(lgbm.predict(X_test), 0, MAX_GPA)
        forest_test = np.clip(forest.predict(X_test), 0, MAX_GPA)
        hist_test = np.clip(hist.predict(X_test), 0, MAX_GPA)
        knn_test = np.clip(knn.predict(X_test_scaled), 0, MAX_GPA)

        knn_reference = NearestNeighbors(
            n_neighbors=min(settings.KNN_K, len(X_train)),
            metric="euclidean",
        ).fit(X_train_scaled)
        knn_val_neighbors = knn_reference.kneighbors(
            X_validation_scaled, return_distance=False
        )
        knn_test_neighbors = knn_reference.kneighbors(X_test_scaled, return_distance=False)
        knn_val_prob = _knn_probabilities(knn_val_neighbors, y_train)
        knn_test_prob = _knn_probabilities(knn_test_neighbors, y_train)
        forest_test_prob = _forest_leaf_probabilities(forest, X_train, X_test, y_train)

        candidate_predictions = {
            "H1": (lgbm_test, knn_test_prob),
            "S1": (
                lgbm_test,
                _normal_residual_probabilities(lgbm_test, y_validation - lgbm_val),
            ),
            "S2": (forest_test, forest_test_prob),
            "S3": (knn_test, knn_test_prob),
            "S4": (
                hist_test,
                _normal_residual_probabilities(hist_test, y_validation - hist_val),
            ),
            "H2": (
                np.clip(0.75 * lgbm_test + 0.25 * knn_test, 0, MAX_GPA),
                knn_test_prob,
            ),
            "H3": (
                np.clip(0.5 * lgbm_test + 0.5 * forest_test, 0, MAX_GPA),
                forest_test_prob,
            ),
        }

        for model_id, (predicted, probabilities) in candidate_predictions.items():
            metrics[model_id][str(cutoff)] = {
                "gpa": {
                    "mae": float(mean_absolute_error(y_test, predicted)),
                    "rmse": float(np.sqrt(mean_squared_error(y_test, predicted))),
                    "r2": float(r2_score(y_test, predicted)),
                },
                "probability": _probability_metrics(probabilities, y_test),
            }
            for row_index, (actual, estimate, row_probabilities) in enumerate(
                zip(y_test, predicted, probabilities)
            ):
                row = {
                    "model_id": model_id,
                    "cutoff": cutoff,
                    "test_row": int(test_indices[row_index]),
                    "actual_gpa": float(actual),
                    "predicted_gpa": float(estimate),
                }
                row.update({
                    f"p_ge_{target_gpa:.1f}": float(probability)
                    for target_gpa, probability in zip(TARGET_GRID, row_probabilities)
                })
                prediction_rows.append(row)

    summary = {
        model_id: {
            "cutoff_count": len(metrics[model_id]),
            "mean_mae": float(np.mean([
                result["gpa"]["mae"] for result in metrics[model_id].values()
            ])),
            "mean_rmse": float(np.mean([
                result["gpa"]["rmse"] for result in metrics[model_id].values()
            ])),
            "mean_r2": float(np.mean([
                result["gpa"]["r2"] for result in metrics[model_id].values()
            ])),
            "mean_brier": float(np.mean([
                result["probability"]["brier"] for result in metrics[model_id].values()
            ])),
            "mean_log_loss": float(np.mean([
                result["probability"]["log_loss"] for result in metrics[model_id].values()
            ])),
            "mean_ece": float(np.mean([
                result["probability"]["ece"] for result in metrics[model_id].values()
            ])),
            "mean_auc": float(np.nanmean([
                result["probability"]["auc"] for result in metrics[model_id].values()
            ])),
            "training_seconds": round(elapsed_by_model[model_id], 3),
        }
        for model_id in MODEL_IDS
    }
    results = {
        "dataset_sha256": __import__("hashlib").sha256(dataset.read_bytes()).hexdigest(),
        "seed": 42,
        "split": {"train": 0.70, "validation": 0.15, "test": 0.15},
        "cutoffs": list(range(1, 8)),
        "target_grid": TARGET_GRID.tolist(),
        "probability_estimators": {
            "H1": "KNN empirical",
            "S1": "validation residual normal distribution",
            "S2": "Random Forest leaf distribution",
            "S3": "KNN empirical",
            "S4": "validation residual normal distribution",
            "H2": "KNN empirical",
            "H3": "Random Forest leaf distribution",
        },
        "metrics_by_model_and_cutoff": metrics,
        "summary": summary,
        "nfr_status": "not measured per candidate; see doc/NFR_BENCHMARK.md",
    }
    (output_dir / "metrics.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )
    pd.DataFrame(prediction_rows).to_csv(output_dir / "predictions.csv", index=False)
    report_lines = [
        "# Candidate Model Comparison",
        "",
        "Fixed seed 42, shared 70/15/15 split, separate models for cutoffs 1–7.",
        "The validation split is used only for the residual-normal probability scale.",
        "NFR is not measured per candidate; do not treat this report as final production approval.",
        "",
        "| Candidate | Mean MAE | Mean RMSE | Mean R² | Mean Brier | Mean LogLoss | Mean ECE | Mean AUC |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for model_id, values in summary.items():
        report_lines.append(
            f"| {model_id} | {values['mean_mae']:.4f} | {values['mean_rmse']:.4f} "
            f"| {values['mean_r2']:.4f} | {values['mean_brier']:.4f} "
            f"| {values['mean_log_loss']:.4f} | {values['mean_ece']:.4f} "
            f"| {values['mean_auc']:.4f} |"
        )
    (output_dir / "report.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    return results


if __name__ == "__main__":
    result = run_model_selection()
    print(json.dumps(result["summary"], indent=2))
