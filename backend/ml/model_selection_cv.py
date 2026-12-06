from __future__ import annotations

import hashlib
import json
import platform
from pathlib import Path

import lightgbm
import numpy as np
import pandas as pd
import sklearn
from lightgbm import LGBMRegressor
from scipy.special import ndtr
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.neighbors import KNeighborsRegressor, NearestNeighbors
from sklearn.preprocessing import StandardScaler

from backend.config import settings
from backend.ml.train import DATASET, _feature_frame


MODEL_IDS = ("H1", "S1", "S2", "S3", "S4", "H2", "H3")
PROBABILITY_VARIANTS = ("native", "isotonic")
TARGET_GRID = np.round(np.arange(2.0, 3.4001, 0.2), 2)
MAX_GPA = 3.480769231
SEEDS = (42, 123, 2026)
N_SPLITS = 5
BOOTSTRAP_SAMPLES = 1000
DISPLAY_TOLERANCE = 0.01
SCORECARD_WEIGHTS = {
    "stability": 25,
    "gpa_accuracy": 20,
    "calibration": 20,
    "confidence_penalty": 10,
    "nfr": 10,
    "reproducibility_deployability": 5,
    "throughput": 5,
    "simplicity": 5,
}


def _strata(target: np.ndarray) -> np.ndarray:
    ranks = pd.Series(target).rank(method="first")
    return pd.qcut(ranks, q=10, labels=False, duplicates="drop").to_numpy()


def make_model_splitter(seed: int, n_splits: int = N_SPLITS) -> StratifiedKFold:
    return StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)


def validate_no_split_leakage(
    train_indices: np.ndarray,
    test_indices: np.ndarray,
    row_count: int,
) -> None:
    train = set(np.asarray(train_indices, dtype=int).tolist())
    test = set(np.asarray(test_indices, dtype=int).tolist())
    if train & test:
        raise ValueError("Train and test folds overlap")
    if train | test != set(range(row_count)):
        raise ValueError("Train and test folds must partition all supplied rows")


def _make_models(seed: int) -> dict:
    return {
        "lgbm": LGBMRegressor(
            n_estimators=200,
            learning_rate=0.05,
            max_depth=6,
            num_leaves=31,
            random_state=seed,
            deterministic=True,
            force_col_wise=True,
            device="cpu",
            verbosity=-1,
            n_jobs=1,
        ),
        "forest": RandomForestRegressor(
            n_estimators=200,
            min_samples_leaf=2,
            random_state=seed,
            n_jobs=1,
        ),
        "hist": HistGradientBoostingRegressor(max_iter=200, random_state=seed),
        "knn": KNeighborsRegressor(
            n_neighbors=min(settings.KNN_K, 50),
            weights="distance",
            n_jobs=1,
        ),
    }


def _knn_probability(
    neighbors: np.ndarray,
    train_gpas: np.ndarray,
) -> np.ndarray:
    neighbor_gpas = train_gpas[neighbors]
    return (neighbor_gpas[:, :, None] >= TARGET_GRID[None, None, :]).mean(axis=1)


def _forest_leaf_probability(
    forest: RandomForestRegressor,
    train_features: np.ndarray,
    evaluation_features: np.ndarray,
    train_gpas: np.ndarray,
) -> np.ndarray:
    probabilities = np.zeros((len(evaluation_features), len(TARGET_GRID)), dtype=float)
    target_labels = train_gpas[:, None] >= TARGET_GRID[None, :]
    for tree in forest.estimators_:
        train_leaves = tree.apply(train_features)
        evaluation_leaves = tree.apply(evaluation_features)
        leaf_to_probability = {}
        for leaf in np.unique(train_leaves):
            leaf_to_probability[leaf] = target_labels[train_leaves == leaf].mean(axis=0)
        for leaf in np.unique(evaluation_leaves):
            rows = np.flatnonzero(evaluation_leaves == leaf)
            if leaf in leaf_to_probability:
                probabilities[rows] += leaf_to_probability[leaf]
    return probabilities / len(forest.estimators_)


def _native_probabilities(
    predictions: dict[str, np.ndarray],
    knn_probabilities: np.ndarray,
    forest_probabilities: np.ndarray,
    residual_sigma: dict[str, float],
) -> dict[str, np.ndarray]:
    result = {
        "H1": knn_probabilities,
        "S2": forest_probabilities,
        "S3": knn_probabilities,
        "H2": knn_probabilities,
        "H3": forest_probabilities,
    }
    for model_id, estimator in (("S1", "lgbm"), ("S4", "hist")):
        z = (predictions[estimator][:, None] - TARGET_GRID[None, :]) / residual_sigma[estimator]
        result[model_id] = ndtr(z)
    return result


def _candidate_gpa_predictions(predictions: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    lgbm = np.clip(predictions["lgbm"], 0, MAX_GPA)
    forest = np.clip(predictions["forest"], 0, MAX_GPA)
    hist = np.clip(predictions["hist"], 0, MAX_GPA)
    knn = np.clip(predictions["knn"], 0, MAX_GPA)
    return {
        "H1": lgbm,
        "S1": lgbm,
        "S2": forest,
        "S3": knn,
        "S4": hist,
        "H2": np.clip(0.75 * lgbm + 0.25 * knn, 0, MAX_GPA),
        "H3": np.clip(0.5 * lgbm + 0.5 * forest, 0, MAX_GPA),
    }


def _fit_and_predict(
    train_raw: np.ndarray,
    evaluation_raw: np.ndarray,
    train_gpas: np.ndarray,
    seed: int,
) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray], dict, dict]:
    imputer = SimpleImputer(strategy="mean")
    train_features = imputer.fit_transform(train_raw)
    evaluation_features = imputer.transform(evaluation_raw)
    scaler = StandardScaler()
    train_scaled = scaler.fit_transform(train_features)
    evaluation_scaled = scaler.transform(evaluation_features)
    models = _make_models(seed)
    model_inputs = {
        "lgbm": (train_features, train_gpas),
        "forest": (train_features, train_gpas),
        "hist": (train_features, train_gpas),
        "knn": (train_scaled, train_gpas),
    }
    for name, model in models.items():
        model.fit(*model_inputs[name])
    predictions = {
        "lgbm": models["lgbm"].predict(evaluation_features),
        "forest": models["forest"].predict(evaluation_features),
        "hist": models["hist"].predict(evaluation_features),
        "knn": models["knn"].predict(evaluation_scaled),
    }
    neighbors = NearestNeighbors(
        n_neighbors=min(settings.KNN_K, len(train_gpas)),
        metric="euclidean",
        n_jobs=1,
    ).fit(train_scaled)
    neighbor_indices = neighbors.kneighbors(evaluation_scaled, return_distance=False)
    knn_probabilities = _knn_probability(neighbor_indices, train_gpas)
    forest_probabilities = _forest_leaf_probability(
        models["forest"], train_features, evaluation_features, train_gpas
    )
    return predictions, {
        "knn": knn_probabilities,
        "forest": forest_probabilities,
    }, {"imputer": imputer, "scaler": scaler}, models


def _probability_metrics(
    probabilities: np.ndarray,
    actual: np.ndarray,
    sample_weight: np.ndarray | None = None,
) -> dict:
    labels = actual[:, None] >= TARGET_GRID[None, :]
    values = np.clip(probabilities, 1e-6, 1 - 1e-6)
    weights = np.ones(len(actual), dtype=float) if sample_weight is None else sample_weight
    expanded_weights = np.repeat(weights, len(TARGET_GRID))
    flat_labels = labels.astype(float).ravel()
    flat_values = values.ravel()
    bins = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    total_weight = expanded_weights.sum()
    for lower, upper in zip(bins[:-1], bins[1:]):
        mask = (flat_values >= lower) & (
            flat_values < upper if upper < 1 else flat_values <= upper
        )
        bin_weight = expanded_weights[mask].sum()
        if bin_weight:
            mean_probability = np.average(flat_values[mask], weights=expanded_weights[mask])
            mean_label = np.average(flat_labels[mask], weights=expanded_weights[mask])
            ece += bin_weight / total_weight * abs(mean_probability - mean_label)
    aucs = []
    for index in range(len(TARGET_GRID)):
        if np.unique(labels[:, index]).size == 2:
            aucs.append(roc_auc_score(
                labels[:, index],
                values[:, index],
                sample_weight=weights,
            ))
    brier = np.average(
        ((values - labels) ** 2).mean(axis=1),
        weights=weights,
    )
    logloss_rows = -(
        labels * np.log(values) + (1 - labels) * np.log(1 - values)
    ).mean(axis=1)
    return {
        "brier": float(brier),
        "log_loss": float(np.average(logloss_rows, weights=weights)),
        "ece": float(ece),
        "auc": float(np.mean(aucs)) if aucs else None,
    }


def _single_target_ece(probabilities: np.ndarray, labels: np.ndarray) -> float:
    probabilities = np.clip(np.asarray(probabilities, dtype=float), 0.0, 1.0)
    labels = np.asarray(labels, dtype=float)
    edges = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    for lower, upper in zip(edges[:-1], edges[1:]):
        mask = (probabilities >= lower) & (
            probabilities < upper if upper < 1 else probabilities <= upper
        )
        if mask.any():
            ece += mask.mean() * abs(probabilities[mask].mean() - labels[mask].mean())
    return float(ece)


def _per_target_reliability(probabilities: np.ndarray, actual: np.ndarray) -> list[dict]:
    rows = []
    labels = actual[:, None] >= TARGET_GRID[None, :]
    edges = np.linspace(0, 1, 11)
    for target_index, target in enumerate(TARGET_GRID):
        values = probabilities[:, target_index]
        for bin_index, (lower, upper) in enumerate(zip(edges[:-1], edges[1:])):
            mask = (values >= lower) & (
                values < upper if upper < 1 else values <= upper
            )
            if mask.any():
                rows.append({
                    "target_gpa": float(target),
                    "bin": bin_index,
                    "count": int(mask.sum()),
                    "mean_predicted": float(values[mask].mean()),
                    "observed_rate": float(labels[mask, target_index].mean()),
                })
    return rows


def _fit_isotonic(
    probabilities: np.ndarray,
    actual: np.ndarray,
) -> list[IsotonicRegression]:
    labels = actual[:, None] >= TARGET_GRID[None, :]
    return [
        IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(
            probabilities[:, index], labels[:, index].astype(float)
        )
        for index in range(len(TARGET_GRID))
    ]


def _apply_isotonic(
    probabilities: np.ndarray,
    calibrators: list[IsotonicRegression],
) -> np.ndarray:
    return np.column_stack([
        calibrators[index].predict(probabilities[:, index])
        for index in range(len(TARGET_GRID))
    ])


def _fit_fold_with_calibration_holdout(
    raw_features: np.ndarray,
    target: np.ndarray,
    outer_train_indices: np.ndarray,
    outer_test_indices: np.ndarray,
    seed: int,
) -> dict:
    outer_train_target = target[outer_train_indices]
    fit_local, calibration_local = train_test_split(
        np.arange(len(outer_train_indices)),
        test_size=0.20,
        random_state=seed + 1009,
        stratify=_strata(outer_train_target),
    )
    validate_no_split_leakage(
        fit_local, calibration_local, len(outer_train_indices)
    )
    fit_indices = outer_train_indices[fit_local]
    calibration_indices = outer_train_indices[calibration_local]
    evaluation_indices = np.concatenate([calibration_indices, outer_test_indices])
    predictions, probabilities, _, _ = _fit_and_predict(
        raw_features[fit_indices],
        raw_features[evaluation_indices],
        target[fit_indices],
        seed,
    )
    calibration_count = len(calibration_indices)
    calibration_predictions = {
        name: values[:calibration_count]
        for name, values in predictions.items()
    }
    test_predictions = {
        name: values[calibration_count:]
        for name, values in predictions.items()
    }
    calibration_probabilities = {
        name: values[:calibration_count]
        for name, values in probabilities.items()
    }
    test_probabilities = {
        name: values[calibration_count:]
        for name, values in probabilities.items()
    }
    calibration_target = target[calibration_indices]
    residual_sigma = {
        name: max(
            float(np.std(
                calibration_target - calibration_predictions[name], ddof=1
            )),
            0.05,
        )
        for name in ("lgbm", "hist")
    }
    calibration_native = _native_probabilities(
        calibration_predictions,
        calibration_probabilities["knn"],
        calibration_probabilities["forest"],
        residual_sigma,
    )
    test_native = _native_probabilities(
        test_predictions,
        test_probabilities["knn"],
        test_probabilities["forest"],
        residual_sigma,
    )
    isotonic_models = {
        model_id: _fit_isotonic(probability, calibration_target)
        for model_id, probability in calibration_native.items()
    }
    confidence_r2 = float(r2_score(
        calibration_target,
        _candidate_gpa_predictions(calibration_predictions)["H1"],
    ))
    penalty = float(
        np.percentile(
            np.abs(calibration_target - calibration_predictions["lgbm"]), 90
        ) * 25
    )
    return {
        "calibration_target": calibration_target,
        "calibration_native": calibration_native,
        "test_predictions": test_predictions,
        "test_native": test_native,
        "isotonic_models": isotonic_models,
        "confidence": float(np.clip(confidence_r2 * 100, 0, 100)),
        "penalty": penalty,
    }


def _bootstrap_metric_intervals(
    rows: pd.DataFrame,
    bootstrap_samples: int,
    seed: int,
) -> dict[str, tuple[float, float]]:
    unique_ids = rows["source_row"].unique()
    if len(unique_ids) < 2:
        return {}
    id_to_index = {int(row_id): index for index, row_id in enumerate(unique_ids)}
    row_groups = rows["source_row"].map(id_to_index).to_numpy()
    actual = rows["actual_gpa"].to_numpy(dtype=float)
    predicted = rows["predicted_gpa"].to_numpy(dtype=float)
    probability_columns = [f"p_ge_{target:.1f}" for target in TARGET_GRID]
    probabilities = np.clip(
        rows[probability_columns].to_numpy(dtype=float), 1e-6, 1 - 1e-6
    )
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(
        len(unique_ids),
        np.full(len(unique_ids), 1.0 / len(unique_ids)),
        size=bootstrap_samples,
    )
    row_multiplicity = np.bincount(row_groups, minlength=len(unique_ids)).astype(float)
    denominator = counts @ row_multiplicity
    denominator = np.maximum(denominator, 1.0)
    absolute_error_sum = np.bincount(
        row_groups, weights=np.abs(actual - predicted), minlength=len(unique_ids)
    )
    squared_error_sum = np.bincount(
        row_groups, weights=(actual - predicted) ** 2, minlength=len(unique_ids)
    )
    actual_sum = np.bincount(row_groups, weights=actual, minlength=len(unique_ids))
    actual_squared_sum = np.bincount(
        row_groups, weights=actual**2, minlength=len(unique_ids)
    )
    brier_per_row = ((probabilities - (actual[:, None] >= TARGET_GRID)) ** 2).mean(axis=1)
    logloss_per_row = -(
        (actual[:, None] >= TARGET_GRID) * np.log(probabilities)
        + (actual[:, None] < TARGET_GRID) * np.log(1 - probabilities)
    ).mean(axis=1)
    brier_sum = np.bincount(
        row_groups, weights=brier_per_row, minlength=len(unique_ids)
    )
    logloss_sum = np.bincount(
        row_groups, weights=logloss_per_row, minlength=len(unique_ids)
    )
    labels = actual[:, None] >= TARGET_GRID[None, :]
    flat_groups = np.repeat(row_groups, len(TARGET_GRID))
    flat_probabilities = probabilities.ravel()
    flat_labels = labels.astype(float).ravel()
    bin_indices = np.minimum(
        (flat_probabilities * 10).astype(int), 9
    )
    bin_gap = np.zeros((len(unique_ids), 10), dtype=float)
    np.add.at(
        bin_gap,
        (flat_groups, bin_indices),
        flat_probabilities - flat_labels,
    )
    ece = np.abs(counts @ bin_gap).sum(axis=1) / (
        denominator * len(TARGET_GRID)
    )
    mae = (counts @ absolute_error_sum) / denominator
    rmse = np.sqrt((counts @ squared_error_sum) / denominator)
    total_actual_squared = counts @ actual_squared_sum
    total_actual = counts @ actual_sum
    sst = np.maximum(
        total_actual_squared - total_actual**2 / denominator,
        np.finfo(float).eps,
    )
    r2 = 1 - (counts @ squared_error_sum) / sst
    brier = (counts @ brier_sum) / denominator
    log_loss = (counts @ logloss_sum) / denominator
    values = {
        "mae": mae,
        "rmse": rmse,
        "r2": r2,
        "brier": brier,
        "log_loss": log_loss,
        "ece": ece,
    }
    return {
        name: (
            float(np.percentile(metric_values, 2.5)),
            float(np.percentile(metric_values, 97.5)),
        )
        for name, metric_values in values.items()
    }


def _summarize(
    per_fold: pd.DataFrame,
    predictions: pd.DataFrame,
    bootstrap_samples: int,
) -> pd.DataFrame:
    rows = []
    metric_names = ("mae", "rmse", "r2", "brier", "log_loss", "ece", "auc")
    grouping = ["model_id", "probability_variant", "cutoff"]
    for group_index, (keys, fold_group) in enumerate(per_fold.groupby(grouping)):
        model_id, variant, cutoff = keys
        matching = predictions[
            (predictions["model_id"] == model_id)
            & (predictions["probability_variant"] == variant)
            & (predictions["cutoff"] == cutoff)
        ]
        intervals = _bootstrap_metric_intervals(
            matching, bootstrap_samples, seed=5000 + group_index
        )
        actual = matching["actual_gpa"].to_numpy(dtype=float)
        predicted = matching["predicted_gpa"].to_numpy(dtype=float)
        probability_columns = [
            f"p_ge_{target:.1f}" for target in TARGET_GRID
        ]
        probability = matching[probability_columns].to_numpy(dtype=float)
        pooled_metrics = {
            "mae": float(mean_absolute_error(actual, predicted)),
            "rmse": float(np.sqrt(mean_squared_error(actual, predicted))),
            "r2": float(r2_score(actual, predicted)),
            **_probability_metrics(probability, actual),
        }
        for metric in metric_names:
            values = fold_group[metric].dropna().to_numpy(dtype=float)
            rows.append({
                "model_id": model_id,
                "probability_variant": variant,
                "cutoff": cutoff,
                "metric": metric,
                "mean": pooled_metrics[metric],
                "std": float(values.std(ddof=1)) if len(values) > 1 else 0.0,
                "ci_low": intervals.get(metric, (None, None))[0],
                "ci_high": intervals.get(metric, (None, None))[1],
            })
    return pd.DataFrame(rows)


def _p_display_rows(
    predictions: pd.DataFrame,
    penalties: dict[int, float],
) -> list[dict]:
    rows = []
    for cutoff, cutoff_predictions in predictions[
        (predictions["model_id"] == "H1")
        & (predictions["probability_variant"] == "native")
    ].groupby("cutoff"):
        penalty_pp = penalties[int(cutoff)]
        raw = cutoff_predictions[
            [f"p_ge_{target:.1f}" for target in TARGET_GRID]
        ].to_numpy(dtype=float)
        displayed = np.clip(raw * 100.0 - penalty_pp, 0, 100) / 100.0
        actual = cutoff_predictions["actual_gpa"].to_numpy(dtype=float)
        labels = actual[:, None] >= TARGET_GRID[None, :]
        for index, target in enumerate(TARGET_GRID):
            raw_column = raw[:, index]
            display_column = displayed[:, index]
            raw_brier = float(np.mean((raw_column - labels[:, index]) ** 2))
            display_brier = float(np.mean((display_column - labels[:, index]) ** 2))
            raw_ece = _single_target_ece(raw_column, labels[:, index])
            display_ece = _single_target_ece(display_column, labels[:, index])
            rows.append({
                "cutoff": int(cutoff),
                "target_gpa": float(target),
                "penalty_percentage_points": float(penalty_pp),
                "raw_brier": raw_brier,
                "display_brier": display_brier,
                "delta_brier": display_brier - raw_brier,
                "raw_ece": raw_ece,
                "display_ece": display_ece,
                "delta_ece": display_ece - raw_ece,
                "passes_plus_0_01": (
                    display_brier - raw_brier <= DISPLAY_TOLERANCE
                    and display_ece - raw_ece <= DISPLAY_TOLERANCE
                ),
            })
    return rows


def run_cv_selection(
    output_dir: Path | None = None,
    seeds: tuple[int, ...] = SEEDS,
    n_splits: int = N_SPLITS,
    bootstrap_samples: int = BOOTSTRAP_SAMPLES,
) -> dict:
    dataset_path = Path(DATASET)
    if not dataset_path.exists():
        raise FileNotFoundError(f"Canonical coded dataset not found: {dataset_path}")
    if len(seeds) < 2 or n_splits < 2:
        raise ValueError("Repeated stratified CV requires at least two seeds and folds")
    frame = pd.read_excel(dataset_path).drop_duplicates().reset_index(drop=True)
    target = frame["GPA"].to_numpy(dtype=float)
    strata = _strata(target)
    counts = np.bincount(strata)
    if counts.min() < n_splits:
        raise ValueError("At least one GPA stratum has fewer rows than the fold count")
    output_dir = output_dir or (
        settings.BASE_DIR / "data" / "experiments" / "model_selection_v2_cv"
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    per_fold_rows = []
    prediction_rows = []
    reliability_rows = []
    display_penalties: dict[int, list[float]] = {cutoff: [] for cutoff in range(1, 8)}
    confidence_rows = []
    split_count = 0

    for cutoff in range(1, 8):
        raw_features, _ = _feature_frame(frame, cutoff)
        for seed in seeds:
            splitter = make_model_splitter(seed, n_splits)
            for fold_index, (train_indices, test_indices) in enumerate(
                splitter.split(raw_features, strata)
            ):
                validate_no_split_leakage(train_indices, test_indices, len(frame))
                split_count += 1
                split_seed = seed * 100 + fold_index * 10 + cutoff
                fold_evaluation = _fit_fold_with_calibration_holdout(
                    raw_features,
                    target,
                    train_indices,
                    test_indices,
                    split_seed,
                )
                confidence_rows.append({
                    "seed": seed,
                    "fold": fold_index + 1,
                    "cutoff": cutoff,
                    "confidence": fold_evaluation["confidence"],
                })
                display_penalties[cutoff].append(fold_evaluation["penalty"])
                test_predictions = fold_evaluation["test_predictions"]
                candidate_gpa = _candidate_gpa_predictions(test_predictions)
                candidate_native = fold_evaluation["test_native"]
                candidate_isotonic = {
                    model_id: _apply_isotonic(
                        candidate_native[model_id],
                        fold_evaluation["isotonic_models"][model_id],
                    )
                    for model_id in MODEL_IDS
                }
                for model_id in MODEL_IDS:
                    for variant, probability in (
                        ("native", candidate_native[model_id]),
                        ("isotonic", candidate_isotonic[model_id]),
                    ):
                        gpa_values = candidate_gpa[model_id]
                        probability_metrics = _probability_metrics(
                            probability, target[test_indices]
                        )
                        per_fold_rows.append({
                            "model_id": model_id,
                            "probability_variant": variant,
                            "cutoff": cutoff,
                            "seed": seed,
                            "fold": fold_index + 1,
                            "mae": float(mean_absolute_error(
                                target[test_indices], gpa_values
                            )),
                            "rmse": float(np.sqrt(mean_squared_error(
                                target[test_indices], gpa_values
                            ))),
                            "r2": float(r2_score(target[test_indices], gpa_values)),
                            **probability_metrics,
                        })
                        reliability = _per_target_reliability(
                            probability, target[test_indices]
                        )
                        for item in reliability:
                            reliability_rows.append({
                                "model_id": model_id,
                                "probability_variant": variant,
                                "cutoff": cutoff,
                                "seed": seed,
                                "fold": fold_index + 1,
                                **item,
                            })
                        for row_offset, source_row in enumerate(test_indices):
                            row = {
                                "model_id": model_id,
                                "probability_variant": variant,
                                "cutoff": cutoff,
                                "seed": seed,
                                "fold": fold_index + 1,
                                "source_row": int(source_row),
                                "actual_gpa": float(target[source_row]),
                                "predicted_gpa": float(gpa_values[row_offset]),
                            }
                            row.update({
                                f"p_ge_{target_gpa:.1f}": float(value)
                                for target_gpa, value in zip(
                                    TARGET_GRID, probability[row_offset]
                                )
                            })
                            prediction_rows.append(row)

    per_fold = pd.DataFrame(per_fold_rows)
    predictions = pd.DataFrame(prediction_rows)
    metrics_summary = _summarize(per_fold, predictions, bootstrap_samples)
    mean_penalties = {
        cutoff: float(np.mean(values))
        for cutoff, values in display_penalties.items()
    }
    p_display = pd.DataFrame(_p_display_rows(predictions, mean_penalties))
    reliability = pd.DataFrame(reliability_rows)
    confidence = pd.DataFrame(confidence_rows)
    confidence_pivot = confidence.pivot_table(
        index=["seed", "fold"], columns="cutoff", values="confidence"
    )
    confidence_pivot = confidence_pivot.sort_index(axis=1)
    monotonic_confidence = np.maximum.accumulate(
        confidence_pivot.to_numpy(dtype=float), axis=1
    )
    confidence_pivot.loc[:, :] = monotonic_confidence
    confidence_adjusted = confidence_pivot.stack().rename("confidence").reset_index()
    confidence_adjusted.columns = ["seed", "fold", "cutoff", "confidence"]
    fold_mae = per_fold[
        (per_fold["model_id"] == "H1")
        & (per_fold["probability_variant"] == "native")
    ].pivot_table(index=["seed", "fold"], columns="cutoff", values="mae")
    fold_mae = fold_mae.reindex(confidence_pivot.index)
    confidence_values = confidence_pivot.to_numpy().ravel()
    error_values = fold_mae.sort_index(axis=1).to_numpy().ravel()
    if len(confidence_values) == len(error_values) and len(confidence_values) > 1:
        confidence_mae_correlation = float(np.corrcoef(
            confidence_values, error_values
        )[0, 1])
    else:
        confidence_mae_correlation = None

    dataset_hash = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    config = {
        "protocol": f"repeated stratified {n_splits}-fold CV",
        "seeds": list(seeds),
        "n_splits": n_splits,
        "cutoffs": list(range(1, 8)),
        "target_grid": TARGET_GRID.tolist(),
        "gpa_stratification_bins": 10,
        "calibration_holdout_fraction": 0.20,
        "bootstrap_samples": bootstrap_samples,
        "bootstrap_unit": "source student row, preserving paired repeated-seed predictions",
        "display_tolerance": DISPLAY_TOLERANCE,
        "scorecard_weights_percent": SCORECARD_WEIGHTS,
        "dataset_sha256": dataset_hash,
        "production_model_artifact_sha256": (
            hashlib.sha256(settings.MODEL_PATH.read_bytes()).hexdigest()
            if settings.MODEL_PATH.exists() else None
        ),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scikit_learn": sklearn.__version__,
        "lightgbm": lightgbm.__version__,
        "platform": platform.platform(),
        "outer_folds_per_cutoff": len(seeds) * n_splits,
        "split_count": split_count,
        "outer_training_fraction": (n_splits - 1) / n_splits,
        "calibration_fraction_of_outer_train": 0.20,
        "effective_estimator_training_fraction": (
            (n_splits - 1) / n_splits * 0.80
        ),
        "candidate_models": list(MODEL_IDS),
        "probability_variants": list(PROBABILITY_VARIANTS),
        "fit_policy": (
            "Within each outer training fold, reserve a stratified 20% calibration "
            "holdout. Imputer, scaler, and estimators fit only on the remaining "
            "outer-training rows; calibration and outer-test rows are never fitted."
        ),
        "determinism": "Fixed seeds and single-threaded estimators.",
    }
    (output_dir / "config.json").write_text(
        json.dumps(config, indent=2), encoding="utf-8"
    )
    per_fold.to_csv(output_dir / "per_fold_metrics.csv", index=False)
    predictions.to_csv(output_dir / "predictions.csv", index=False)
    metrics_summary.to_csv(output_dir / "metrics_summary.csv", index=False)
    reliability.to_csv(output_dir / "reliability.csv", index=False)
    p_display.to_csv(output_dir / "p_display_validation.csv", index=False)
    confidence_adjusted.to_csv(output_dir / "confidence_by_fold.csv", index=False)
    confidence_report = {
        "confidence_mae_correlation": confidence_mae_correlation,
        "confidence_is_non_decreasing_after_monotonic_enforcement": True,
        "note": (
            "Correlation compares monotonic per-fold H1 validation confidence "
            "with outer-fold H1 MAE; interpret cautiously with a small dataset."
        ),
    }
    (output_dir / "confidence_validation.json").write_text(
        json.dumps(confidence_report, indent=2), encoding="utf-8"
    )
    return {
        "output_dir": output_dir,
        "config": config,
        "per_fold_metrics": per_fold,
        "predictions": predictions,
        "metrics_summary": metrics_summary,
        "p_display_validation": p_display,
        "confidence_validation": confidence_report,
        "split_count": split_count,
        "mean_penalties": mean_penalties,
    }
