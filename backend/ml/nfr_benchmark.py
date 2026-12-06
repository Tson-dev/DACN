from __future__ import annotations

import argparse
import hashlib
import json
import os
import pickle
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import psutil
import platform
from lightgbm import LGBMRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.neighbors import KNeighborsRegressor, NearestNeighbors
from sklearn.preprocessing import StandardScaler

from backend.config import settings
from backend.ml.model_selection_cv import MAX_GPA, TARGET_GRID, _knn_probability
from backend.ml.train import DATASET, _feature_frame


MODEL_IDS = ("H1", "S1", "S2", "S3", "S4", "H2", "H3")
BENCHMARK_CUTOFF = 4
SEED = 42042
SEQUENTIAL_REQUESTS = 1000
WARMUP_REQUESTS = 50
CONCURRENCY_WORKERS = 20
REQUESTS_PER_WORKER = 50


def _fit_candidate_bundles() -> dict[str, dict]:
    dataset = Path(DATASET)
    if not dataset.exists():
        raise FileNotFoundError(f"Canonical coded dataset not found: {dataset}")
    frame = pd.read_excel(dataset).drop_duplicates().reset_index(drop=True)
    target = frame["GPA"].to_numpy(dtype=float)
    raw_features, _ = _feature_frame(frame, BENCHMARK_CUTOFF)
    imputer = SimpleImputer(strategy="mean")
    features = imputer.fit_transform(raw_features)
    scaler = StandardScaler()
    scaled = scaler.fit_transform(features)
    model_kwargs = {
        "random_state": SEED,
        "n_jobs": 1,
    }
    lgbm = LGBMRegressor(
        n_estimators=200,
        learning_rate=0.05,
        max_depth=6,
        num_leaves=31,
        deterministic=True,
        force_col_wise=True,
        device="cpu",
        verbosity=-1,
        **model_kwargs,
    ).fit(features, target)
    forest = RandomForestRegressor(
        n_estimators=200,
        min_samples_leaf=2,
        **model_kwargs,
    ).fit(features, target)
    hist = HistGradientBoostingRegressor(max_iter=200, random_state=SEED).fit(
        features, target
    )
    knn = KNeighborsRegressor(
        n_neighbors=min(settings.KNN_K, len(target)),
        weights="distance",
        n_jobs=1,
    ).fit(scaled, target)
    reference = NearestNeighbors(
        n_neighbors=min(settings.KNN_K, len(target)),
        metric="euclidean",
        n_jobs=1,
    ).fit(scaled)
    target_labels = target[:, None] >= TARGET_GRID[None, :]
    forest_leaf_probabilities = []
    for tree in forest.estimators_:
        train_leaves = tree.apply(features)
        forest_leaf_probabilities.append({
            int(leaf): target_labels[train_leaves == leaf].mean(axis=0)
            for leaf in np.unique(train_leaves)
        })
    shared = {
        "imputer": imputer,
        "scaler": scaler,
        "lgbm": lgbm,
        "forest": forest,
        "hist": hist,
        "knn": knn,
        "reference": reference,
        "train_features": features,
        "train_scaled": scaled,
        "train_gpas": target,
        "forest_leaf_probabilities": forest_leaf_probabilities,
        "sample_vector": raw_features[0],
        "residual_sigma": 0.25,
    }
    bundle_fields = {
        "H1": {
            "imputer",
            "scaler",
            "lgbm",
            "reference",
            "train_gpas",
            "sample_vector",
        },
        "S1": {"imputer", "lgbm", "sample_vector", "residual_sigma"},
        "S2": {
            "imputer",
            "forest",
            "train_features",
            "train_gpas",
            "forest_leaf_probabilities",
            "sample_vector",
        },
        "S3": {
            "imputer",
            "scaler",
            "knn",
            "reference",
            "train_gpas",
            "sample_vector",
        },
        "S4": {"imputer", "hist", "sample_vector", "residual_sigma"},
        "H2": {
            "imputer",
            "scaler",
            "lgbm",
            "knn",
            "reference",
            "train_gpas",
            "sample_vector",
        },
        "H3": {
            "imputer",
            "lgbm",
            "forest",
            "train_features",
            "train_gpas",
            "forest_leaf_probabilities",
            "sample_vector",
        },
    }
    bundles = {}
    for model_id in MODEL_IDS:
        bundles[model_id] = {
            "format": "candidate_nfr_v1",
            "model_id": model_id,
            "cutoff": BENCHMARK_CUTOFF,
            **{
                key: value
                for key, value in shared.items()
                if key in bundle_fields[model_id]
            },
        }
    return bundles


def predict_candidate(bundle: dict, raw_vector: np.ndarray) -> tuple[float, np.ndarray]:
    raw_matrix = np.asarray(raw_vector, dtype=float).reshape(1, -1)
    features = bundle["imputer"].transform(raw_matrix)
    candidate = bundle["model_id"]
    models = bundle
    scaled = (
        bundle["scaler"].transform(features)
        if candidate in {"H1", "S3", "H2"}
        else None
    )
    needs_lgbm = candidate in {"H1", "S1", "H2", "H3"}
    needs_forest = candidate in {"S2", "H3"}
    needs_hist = candidate == "S4"
    needs_knn = candidate in {"S3", "H2"}
    lgbm_prediction = (
        float(np.clip(models["lgbm"].predict(features)[0], 0, MAX_GPA))
        if needs_lgbm else None
    )
    forest_prediction = (
        float(np.clip(models["forest"].predict(features)[0], 0, MAX_GPA))
        if needs_forest else None
    )
    hist_prediction = (
        float(np.clip(models["hist"].predict(features)[0], 0, MAX_GPA))
        if needs_hist else None
    )
    knn_prediction = (
        float(np.clip(models["knn"].predict(scaled)[0], 0, MAX_GPA))
        if needs_knn else None
    )
    if candidate in {"H1", "S3", "H2"}:
        neighbor_indices = models["reference"].kneighbors(
            scaled, return_distance=False
        )
        knn_probability = _knn_probability(
            neighbor_indices, models["train_gpas"]
        )[0]
    else:
        knn_probability = None
    if needs_forest:
        forest_probability = _cached_forest_probability(
            models["forest"], features, models["forest_leaf_probabilities"]
        )[0]
    else:
        forest_probability = None
    if candidate == "H1":
        predicted, probability = lgbm_prediction, knn_probability
    elif candidate == "S1":
        predicted = lgbm_prediction
        probability = _normal_probability(lgbm_prediction, models["residual_sigma"])
    elif candidate == "S2":
        predicted, probability = forest_prediction, forest_probability
    elif candidate == "S3":
        predicted, probability = knn_prediction, knn_probability
    elif candidate == "S4":
        predicted = hist_prediction
        probability = _normal_probability(hist_prediction, models["residual_sigma"])
    elif candidate == "H2":
        predicted = 0.75 * lgbm_prediction + 0.25 * knn_prediction
        probability = knn_probability
    elif candidate == "H3":
        predicted = 0.5 * lgbm_prediction + 0.5 * forest_prediction
        probability = forest_probability
    else:
        raise ValueError(f"Unknown benchmark candidate: {candidate}")
    return float(np.clip(predicted, 0, MAX_GPA)), probability


def _normal_probability(predicted: float, sigma: float) -> np.ndarray:
    from scipy.special import ndtr

    return ndtr((predicted - TARGET_GRID) / max(float(sigma), 0.05))


def _cached_forest_probability(
    forest: RandomForestRegressor,
    features: np.ndarray,
    leaf_probabilities: list[dict[int, np.ndarray]],
) -> np.ndarray:
    probabilities = np.zeros((len(features), len(TARGET_GRID)), dtype=float)
    for tree, leaf_map in zip(forest.estimators_, leaf_probabilities):
        leaves = tree.apply(features)
        for row_index, leaf in enumerate(leaves):
            probabilities[row_index] += leaf_map.get(
                int(leaf), np.zeros(len(TARGET_GRID))
            )
    return probabilities / len(forest.estimators_)


def _worker(artifact_path: Path, cold_start_only: bool) -> dict:
    process = psutil.Process(os.getpid())
    rss_after_import = process.memory_info().rss / (1024 * 1024)
    started = time.perf_counter()
    with artifact_path.open("rb") as handle:
        bundle = pickle.load(handle)
    loaded_at = time.perf_counter()
    if cold_start_only:
        return {
            "model_id": bundle["model_id"],
            "model_load_ms": (loaded_at - started) * 1000,
            "rss_after_import_mb": rss_after_import,
            "rss_after_load_mb": process.memory_info().rss / (1024 * 1024),
        }

    sample = bundle["sample_vector"]
    for _ in range(WARMUP_REQUESTS):
        predict_candidate(bundle, sample)
    latency_ms = []
    for _ in range(SEQUENTIAL_REQUESTS):
        request_started = time.perf_counter()
        predict_candidate(bundle, sample)
        latency_ms.append((time.perf_counter() - request_started) * 1000)
    rss_after_sequential = process.memory_info().rss / (1024 * 1024)

    def request_chunk() -> list[float]:
        values = []
        for _ in range(REQUESTS_PER_WORKER):
            request_started = time.perf_counter()
            predict_candidate(bundle, sample)
            values.append((time.perf_counter() - request_started) * 1000)
        return values

    concurrency_started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=CONCURRENCY_WORKERS) as executor:
        concurrent_latencies = [
            latency
            for worker_latencies in executor.map(
                lambda _worker_index: request_chunk(),
                range(CONCURRENCY_WORKERS),
            )
            for latency in worker_latencies
        ]
    concurrency_seconds = time.perf_counter() - concurrency_started
    return {
        "model_id": bundle["model_id"],
        "rss_after_import_mb": rss_after_import,
        "rss_after_load_mb": process.memory_info().rss / (1024 * 1024),
        "rss_after_1000_requests_mb": rss_after_sequential,
        "sequential_latency_ms": {
            percentile: float(np.percentile(latency_ms, value))
            for percentile, value in (("p50", 50), ("p95", 95), ("p99", 99))
        },
        "sequential_request_count": len(latency_ms),
        "concurrency": {
            "workers": CONCURRENCY_WORKERS,
            "requests_per_worker": REQUESTS_PER_WORKER,
            "request_count": len(concurrent_latencies),
            "elapsed_seconds": concurrency_seconds,
            "throughput_requests_per_second": (
                len(concurrent_latencies) / concurrency_seconds
            ),
            "latency_p95_ms": float(np.percentile(concurrent_latencies, 95)),
            "errors": 0,
        },
    }


def _run_worker(artifact_path: Path, cold_start_only: bool) -> tuple[dict, float]:
    command = [
        sys.executable,
        "-m",
        "backend.ml.nfr_benchmark",
        "--worker",
        str(artifact_path),
    ]
    if cold_start_only:
        command.append("--cold-start-only")
    started = time.perf_counter()
    result = subprocess.run(
        command,
        cwd=settings.BASE_DIR,
        check=True,
        capture_output=True,
        text=True,
        timeout=240,
    )
    elapsed_ms = (time.perf_counter() - started) * 1000
    return json.loads(result.stdout), elapsed_ms


def run_nfr_benchmarks(output_dir: Path) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    bundles = _fit_candidate_bundles()
    results = {}
    with tempfile.TemporaryDirectory(prefix="gpa-v2-nfr-") as temp_dir:
        temp_path = Path(temp_dir)
        for model_id, bundle in bundles.items():
            artifact_path = temp_path / f"{model_id}.pkl"
            with artifact_path.open("wb") as handle:
                pickle.dump(bundle, handle, protocol=pickle.HIGHEST_PROTOCOL)
            run_result, _ = _run_worker(artifact_path, cold_start_only=False)
            cold_starts = [
                _run_worker(artifact_path, cold_start_only=True)[1]
                for _ in range(3)
            ]
            run_result["cold_start_ms"] = {
                "runs": 3,
                "median": float(statistics.median(cold_starts)),
                "min": float(min(cold_starts)),
                "max": float(max(cold_starts)),
            }
            run_result["artifact_size_mb"] = artifact_path.stat().st_size / (
                1024 * 1024
            )
            run_result["artifact_sha256"] = hashlib.sha256(
                artifact_path.read_bytes()
            ).hexdigest()
            run_result["artifact_file_count"] = 1
            run_result["hard_gates"] = {
                "sequential_p95_under_100_ms": (
                    run_result["sequential_latency_ms"]["p95"] <= 100
                ),
                "rss_under_500_mb": (
                    run_result["rss_after_1000_requests_mb"] <= 500
                ),
                "concurrency_has_no_errors": (
                    run_result["concurrency"]["errors"] == 0
                ),
                "candidate_bundle_loads": True,
            }
            results[model_id] = run_result
    report = {
        "protocol": {
            "cutoff": BENCHMARK_CUTOFF,
            "warmup_requests": WARMUP_REQUESTS,
            "sequential_requests": SEQUENTIAL_REQUESTS,
            "cold_start_process_runs": 3,
            "concurrency_workers": CONCURRENCY_WORKERS,
            "requests_per_worker": REQUESTS_PER_WORKER,
            "timeout_seconds_per_worker_process": 240,
            "model_fit_data": (
                "Canonical dataset was used only to construct candidate bundles for "
                "resource measurement; these fits are excluded from predictive metrics."
            ),
            "artifact_scope": (
                "One representative cutoff-4 candidate bundle per model; total deployed "
                "size across cutoffs 1-7 will be larger."
            ),
            "limitations": (
                "In-process estimator throughput, not HTTP/API server throughput. "
                "Thread concurrency is measured on this host only."
            ),
        },
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "logical_cpu_count": os.cpu_count(),
            "machine": platform_machine(),
            "processor": platform.processor(),
            "system_memory_mb": psutil.virtual_memory().total / (1024 * 1024),
        },
        "models": results,
    }
    (output_dir / "nfr_benchmark.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    return report


def platform_machine() -> str:
    import platform

    return platform.machine()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--cold-start-only", action="store_true")
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(_worker(args.worker, args.cold_start_only)))
    else:
        output = settings.BASE_DIR / "data" / "experiments" / "model_selection_v2_cv"
        run_nfr_benchmarks(output)


if __name__ == "__main__":
    main()
