import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from backend.ml.model_selection_cv import (
    SCORECARD_WEIGHTS,
    TARGET_GRID,
    _bootstrap_metric_intervals,
    _forest_leaf_probability,
    _summarize,
    validate_no_split_leakage,
)
from backend.ml.nfr_benchmark import _cached_forest_probability


def test_model_selection_weights_total_one_hundred_percent():
    assert sum(SCORECARD_WEIGHTS.values()) == 100


def test_split_leakage_guard_rejects_overlapping_indices():
    try:
        validate_no_split_leakage(
            np.array([0, 1, 2]),
            np.array([2, 3]),
            row_count=4,
        )
        assert False, "overlapping train/test folds must be rejected"
    except ValueError as exc:
        assert "overlap" in str(exc)


def test_bootstrap_intervals_are_repeatable_and_finite():
    rows = []
    for seed, actual_values in ((42, [2.4, 3.2, 2.8]), (123, [2.5, 3.1, 2.7])):
        for source_row, actual in enumerate(actual_values):
            row = {
                "source_row": source_row,
                "actual_gpa": actual,
                "predicted_gpa": actual + 0.1,
            }
            row.update({
                f"p_ge_{target:.1f}": float(actual >= target) * 0.8 + 0.1
                for target in TARGET_GRID
            })
            rows.append(row)
    frame = pd.DataFrame(rows)
    first = _bootstrap_metric_intervals(frame, bootstrap_samples=30, seed=7)
    second = _bootstrap_metric_intervals(frame, bootstrap_samples=30, seed=7)
    assert first == second
    assert set(first) == {"mae", "rmse", "r2", "brier", "log_loss", "ece"}
    assert all(
        np.isfinite(bound)
        for interval in first.values()
        for bound in interval
    )


def test_summary_uses_pooled_predictions_with_clustered_bootstrap_ci():
    rows = []
    for seed, actual_values in ((42, [2.4, 3.2, 2.8, 3.4]), (123, [2.4, 3.2, 2.8, 3.4])):
        for source_row, actual in enumerate(actual_values):
            row = {
                "model_id": "H1",
                "probability_variant": "native",
                "cutoff": 1,
                "seed": seed,
                "fold": seed,
                "source_row": source_row,
                "actual_gpa": actual,
                "predicted_gpa": actual + 0.1,
            }
            row.update({
                f"p_ge_{target:.1f}": float(actual >= target) * 0.8 + 0.1
                for target in TARGET_GRID
            })
            rows.append(row)
    predictions = pd.DataFrame(rows)
    per_fold = pd.DataFrame([
        {
            "model_id": "H1",
            "probability_variant": "native",
            "cutoff": 1,
            "seed": seed,
            "fold": seed,
            "mae": mae,
            "rmse": mae,
            "r2": 0.8,
            "brier": 0.1,
            "log_loss": 0.2,
            "ece": 0.05,
            "auc": 0.9,
        }
        for seed, mae in ((42, 0.09), (123, 0.11))
    ])

    summary = _summarize(per_fold, predictions, bootstrap_samples=30)
    mae = summary[summary.metric == "mae"].iloc[0]
    assert np.isclose(mae["mean"], 0.1)
    assert mae["ci_low"] <= mae["mean"] <= mae["ci_high"]
    assert np.isclose(mae["std"], np.std([0.09, 0.11], ddof=1))


def test_cached_forest_probability_matches_direct_leaf_evaluation():
    features = np.array([
        [0.0, 1.0], [1.0, 0.0], [2.0, 1.0],
        [3.0, 0.0], [4.0, 1.0], [5.0, 0.0],
    ])
    target = np.array([2.0, 2.2, 2.5, 2.8, 3.1, 3.4])
    forest = RandomForestRegressor(
        n_estimators=5,
        min_samples_leaf=1,
        random_state=17,
        n_jobs=1,
    ).fit(features, target)
    labels = target[:, None] >= TARGET_GRID[None, :]
    leaf_cache = []
    for tree in forest.estimators_:
        leaves = tree.apply(features)
        leaf_cache.append({
            int(leaf): labels[leaves == leaf].mean(axis=0)
            for leaf in np.unique(leaves)
        })

    direct = _forest_leaf_probability(
        forest, features, features[:2], target
    )
    cached = _cached_forest_probability(forest, features[:2], leaf_cache)
    np.testing.assert_allclose(cached, direct)
