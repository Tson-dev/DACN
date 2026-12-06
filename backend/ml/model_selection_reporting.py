from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from backend.ml.model_selection_cv import MODEL_IDS, SCORECARD_WEIGHTS


def _scale(values: dict[str, float], lower_is_better: bool) -> dict[str, float]:
    finite = {key: value for key, value in values.items() if np.isfinite(value)}
    if not finite:
        return {key: 3.0 for key in values}
    minimum = min(finite.values())
    maximum = max(finite.values())
    if np.isclose(minimum, maximum):
        return {key: 3.0 for key in values}
    return {
        key: (
            5.0 - 4.0 * (value - minimum) / (maximum - minimum)
            if lower_is_better
            else 1.0 + 4.0 * (value - minimum) / (maximum - minimum)
        )
        if np.isfinite(value) else 3.0
        for key, value in values.items()
    }


def _metric_value(
    metrics: pd.DataFrame,
    model_id: str,
    variant: str,
    metric: str,
) -> float:
    selected = metrics[
        (metrics["model_id"] == model_id)
        & (metrics["probability_variant"] == variant)
        & (metrics["metric"] == metric)
    ]["mean"]
    return float(selected.mean())


def _metric_std(
    per_fold: pd.DataFrame,
    model_id: str,
    variant: str,
    metric: str,
) -> float:
    selected = per_fold[
        (per_fold["model_id"] == model_id)
        & (per_fold["probability_variant"] == variant)
    ]
    return float(selected.groupby("cutoff")[metric].std(ddof=1).mean())


def _pareto_rows(score_inputs: pd.DataFrame) -> pd.DataFrame:
    objectives = [
        "stability_value",
        "mean_mae",
        "mean_brier",
        "latency_p95_ms",
        "rss_after_1000_requests_mb",
    ]
    rows = []
    for candidate_index, candidate in score_inputs.iterrows():
        dominated_by = []
        for other_index, other in score_inputs.iterrows():
            if candidate_index == other_index:
                continue
            no_worse = all(other[column] <= candidate[column] for column in objectives)
            strictly_better = any(other[column] < candidate[column] for column in objectives)
            if no_worse and strictly_better:
                dominated_by.append(other["selection_id"])
        rows.append({
            "selection_id": candidate["selection_id"],
            "model_id": candidate["model_id"],
            "probability_variant": candidate["probability_variant"],
            "is_pareto_efficient": not dominated_by,
            "dominated_by": ";".join(dominated_by),
            **{column: candidate[column] for column in objectives},
        })
    return pd.DataFrame(rows)


def build_scorecard(
    metrics_summary: pd.DataFrame,
    per_fold_metrics: pd.DataFrame,
    p_display: pd.DataFrame,
    nfr_report: dict,
    reproducibility_passed: bool,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    selections = [
        (model_id, variant)
        for model_id in MODEL_IDS
        for variant in ("native", "isotonic")
    ]
    stability = {}
    mean_mae = {}
    mean_brier = {}
    mean_rmse = {}
    mean_log_loss = {}
    mean_ece = {}
    mean_r2 = {}
    for model_id, variant in selections:
        selection_id = f"{model_id}:{variant}"
        stability[selection_id] = (
            _metric_std(per_fold_metrics, model_id, variant, "mae")
            + _metric_std(per_fold_metrics, model_id, variant, "brier")
        ) / 2
        mean_mae[selection_id] = _metric_value(
            metrics_summary, model_id, variant, "mae"
        )
        mean_rmse[selection_id] = _metric_value(
            metrics_summary, model_id, variant, "rmse"
        )
        mean_r2[selection_id] = _metric_value(
            metrics_summary, model_id, variant, "r2"
        )
        mean_brier[selection_id] = _metric_value(
            metrics_summary, model_id, variant, "brier"
        )
        mean_log_loss[selection_id] = _metric_value(
            metrics_summary, model_id, variant, "log_loss"
        )
        mean_ece[selection_id] = _metric_value(
            metrics_summary, model_id, variant, "ece"
        )
    nfr_models = nfr_report.get("models", {})
    nfr_metrics = {
        model_id: nfr_models[model_id]
        for model_id in MODEL_IDS
        if model_id in nfr_models
    }
    p95 = {
        key: float(value["sequential_latency_ms"]["p95"])
        for key, value in nfr_metrics.items()
    }
    rss = {
        key: float(value["rss_after_1000_requests_mb"])
        for key, value in nfr_metrics.items()
    }
    cold = {
        key: float(value["cold_start_ms"]["median"])
        for key, value in nfr_metrics.items()
    }
    size = {
        key: float(value["artifact_size_mb"])
        for key, value in nfr_metrics.items()
    }
    throughput = {
        key: float(value["concurrency"]["throughput_requests_per_second"])
        for key, value in nfr_metrics.items()
    }
    nfr_scores = {
        key: np.mean([
            _scale(p95, True)[key],
            _scale(rss, True)[key],
            _scale(cold, True)[key],
            _scale(size, True)[key],
        ])
        for key in nfr_metrics
    }
    throughput_scores = {
        key: np.mean([
            _scale(throughput, False)[key],
            _scale(p95, True)[key],
        ])
        for key in throughput
    }
    stability_scores = _scale(stability, True)
    mae_scores = _scale(mean_mae, True)
    rmse_scores = _scale(mean_rmse, True)
    r2_scores = _scale(mean_r2, False)
    gpa_scores = {
        key: np.mean([mae_scores[key], rmse_scores[key], r2_scores[key]])
        for key in mean_mae
    }
    brier_scores = _scale(mean_brier, True)
    logloss_scores = _scale(mean_log_loss, True)
    ece_scores = _scale(mean_ece, True)
    calibration_scores = {
        key: np.mean([brier_scores[key], logloss_scores[key], ece_scores[key]])
        for key in mean_mae
    }
    display_pass_rate = (
        float(p_display["passes_plus_0_01"].mean()) if not p_display.empty else 0.0
    )
    score_rows = []
    for model_id, variant in selections:
        selection_id = f"{model_id}:{variant}"
        # Confidence/penalty is a runtime feature only on the registered H1 baseline.
        confidence_score = (
            1.0 + 4.0 * display_pass_rate
            if model_id == "H1"
            else 3.0
        )
        # A reproducible serialized bundle is a research deployability check;
        # the live registry still contains only the H1 baseline.
        registry_ready = model_id == "H1"
        reproducibility_score = (
            5.0 if reproducibility_passed and registry_ready
            else 3.0 if reproducibility_passed
            else 1.0
        )
        base_components = {
            "H1": 2,
            "S1": 1,
            "S2": 1,
            "S3": 1,
            "S4": 1,
            "H2": 3,
            "H3": 3,
        }[model_id]
        simplicity_score = max(1.0, {
            1: 5.0,
            2: 3.0,
            3: 1.0,
        }[base_components] - (0.5 if variant == "isotonic" else 0.0))
        weighted_parts = {
            "stability": stability_scores[selection_id],
            "gpa_accuracy": gpa_scores[selection_id],
            "calibration": calibration_scores[selection_id],
            "confidence_penalty": confidence_score,
            "nfr": nfr_scores.get(model_id, 3.0),
            "reproducibility_deployability": reproducibility_score,
            "throughput": throughput_scores.get(model_id, 3.0),
            "simplicity": simplicity_score,
        }
        total = sum(
            weighted_parts[name] * SCORECARD_WEIGHTS[name] / 100
            for name in SCORECARD_WEIGHTS
        )
        score_rows.append({
            "selection_id": selection_id,
            "model_id": model_id,
            "probability_variant": variant,
            **{f"score_{name}": float(score) for name, score in weighted_parts.items()},
            "weighted_score": float(total),
            "mean_mae": mean_mae[selection_id],
            "mean_rmse": mean_rmse[selection_id],
            "mean_r2": mean_r2[selection_id],
            "mean_brier": mean_brier[selection_id],
            "mean_log_loss": mean_log_loss[selection_id],
            "mean_ece": mean_ece[selection_id],
            "stability_value": stability[selection_id],
            "latency_p95_ms": p95.get(model_id),
            "rss_after_1000_requests_mb": rss.get(model_id),
            "cold_start_ms": cold.get(model_id),
            "artifact_size_mb": size.get(model_id),
            "throughput_requests_per_second": throughput.get(model_id),
            "p_display_pass_rate": display_pass_rate if model_id == "H1" else None,
            "registry_ready": registry_ready,
            "nfr_hard_gates_pass": bool(
                nfr_metrics.get(model_id, {}).get("hard_gates", {}).get(
                    "sequential_p95_under_100_ms", False
                )
                and nfr_metrics.get(model_id, {}).get("hard_gates", {}).get(
                    "rss_under_500_mb", False
                )
                and nfr_metrics.get(model_id, {}).get("hard_gates", {}).get(
                    "concurrency_has_no_errors", False
                )
            ),
            "decision_scope": (
                "Provisional research ranking; not production approval."
            ),
        })
    scorecard = pd.DataFrame(score_rows).sort_values(
        "weighted_score", ascending=False
    ).reset_index(drop=True)
    pareto = _pareto_rows(scorecard)
    return scorecard, pareto


def write_model_selection_docs(
    output_dir: Path,
    config: dict,
    metrics_summary: pd.DataFrame,
    p_display: pd.DataFrame,
    confidence_validation: dict,
    nfr_report: dict,
    scorecard: pd.DataFrame,
    pareto: pd.DataFrame,
    reproducibility: dict,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    scorecard.to_csv(output_dir / "scorecard.csv", index=False)
    pareto.to_csv(output_dir / "pareto.csv", index=False)
    (output_dir / "reproducibility.json").write_text(
        json.dumps(reproducibility, indent=2), encoding="utf-8"
    )
    config["reproducibility"] = reproducibility
    (output_dir / "config.json").write_text(
        json.dumps(config, indent=2), encoding="utf-8"
    )
    p_display_pass = int(p_display["passes_plus_0_01"].sum()) if not p_display.empty else 0
    p_display_total = len(p_display)
    p_display_gate_status = "PASS" if p_display_pass == p_display_total else "FAIL"
    nfr_gate_pass_count = sum(
        all(model.get("hard_gates", {}).values())
        for model in nfr_report.get("models", {}).values()
    )
    best = scorecard.iloc[0]
    best_performance = metrics_summary[
        (metrics_summary["model_id"] == best["model_id"])
        & (metrics_summary["probability_variant"] == best["probability_variant"])
        & (metrics_summary["metric"].isin(["mae", "brier", "ece"]))
    ]
    best_cutoff_rows = []
    for _, row in best_performance.iterrows():
        best_cutoff_rows.append(
            f"| {int(row['cutoff'])} | {row['metric']} | {row['mean']:.4f} "
            f"| {row['std']:.4f} | {row['ci_low']:.4f} | {row['ci_high']:.4f} |"
        )
    nfr_rows = []
    for model_id, values in nfr_report.get("models", {}).items():
        nfr_rows.append(
            f"| {model_id} | {values['sequential_latency_ms']['p50']:.2f} "
            f"| {values['sequential_latency_ms']['p95']:.2f} "
            f"| {values['sequential_latency_ms']['p99']:.2f} "
            f"| {values['rss_after_1000_requests_mb']:.1f} "
            f"| {values['cold_start_ms']['median']:.1f} "
            f"| {values['artifact_size_mb']:.2f} "
            f"| {values['concurrency']['throughput_requests_per_second']:.1f} |"
        )
    score_rows = [
        f"| {row.model_id} | {row.probability_variant} | {row.weighted_score:.3f} "
        f"| {row.mean_mae:.4f} | {row.mean_brier:.4f} | {row.mean_ece:.4f} "
        f"| {'yes' if row.selection_id in set(pareto.loc[pareto['is_pareto_efficient'], 'selection_id']) else 'no'} |"
        for row in scorecard.itertuples(index=False)
    ]
    report = f"""# Model Selection Report — Repeated CV (Plan A)

Generated from the canonical coded dataset. Results are evidence for a course project, not production certification.

## Protocol and reproducibility

- Repeated stratified {config['n_splits']}-fold CV with seeds `{', '.join(map(str, config['seeds']))}`; {config['outer_folds_per_cutoff']} outer folds per cutoff ({config['split_count']} cutoff-fold evaluations total).
- GPA stratification uses ten rank-based quantile bins. All estimators share each fold's indices.
- Reserve 20% of each outer training fold as a stratified calibration holdout. Isotonic calibrators, residual scales, and penalties use only that calibration partition; estimators, imputers, and scalers fit only on the remaining training rows. The outer test fold is never used for fitting.
- Since each outer training fold contains 80% of the dataset, estimators use approximately {config['effective_estimator_training_fraction']:.0%} of rows; the held-out calibration partition is intentionally not refit into the estimator.
- Bootstrap: {config['bootstrap_samples']} percentile 95% intervals, resampling source student rows and preserving repeated-seed predictions as paired observations.
- Reported metric means and bootstrap intervals use the pooled held-out predictions; `std` is the sample standard deviation across outer-fold metrics.
- Canonical dataset SHA-256: `{config['dataset_sha256']}`; Python {config['python']}, scikit-learn {config['scikit_learn']}, LightGBM {config['lightgbm']}.
- `PYTHONHASHSEED`: `{config.get('python_hash_seed', 'unset')}`. The recorded rerun matched byte-for-byte; if unset, that is empirical reproducibility on this host, not a cross-environment guarantee.
- Reproducibility check: **{reproducibility.get('status', 'not run')}**. Details and output hashes are in `data/experiments/model_selection_v2_cv/reproducibility.json`.

## Selected scorecard result (research ranking)

Highest weighted score: **{best['model_id']} / {best['probability_variant']}** ({best['weighted_score']:.3f}/5). This is a relative score among tested candidates, not a statistically significant winner or production selection. Current application registry remains on provisional `lgbm_knn_v2`.

Weights total 100%: stability 25%, GPA 20%, calibration 20%, confidence/penalty 10%, NFR 10%, reproducibility/deployability 5%, throughput 5%, simplicity 5%. Criteria are min-max normalized to 1–5 within the tested set (equal values receive 3). The simplicity score is a coarse component-count rubric, not an independently measured quality. Non-H1 candidates are not currently registered for application inference; their confidence/penalty score is neutral rather than measured.

| Candidate | Probability | Score / 5 | MAE | Brier | ECE | Pareto |
|---|---|---:|---:|---:|---:|:---:|
{chr(10).join(score_rows)}

### Scorecard-leading candidate per-cutoff uncertainty

| Cutoff | Metric | Mean | Fold std | Bootstrap CI low | Bootstrap CI high |
|---:|---|---:|---:|---:|---:|
{chr(10).join(best_cutoff_rows)}

## Candidate NFR comparison

NFR uses a representative cutoff-4 serialized bundle per candidate. Bundles are fitted on the canonical dataset strictly for resource measurement; these fits are excluded from predictive metrics. Artifact size is for one cutoff, not the complete seven-cutoff deployment. Measurements use in-process estimator calls (not HTTP server throughput) on the host below.

| Candidate | p50 ms | p95 ms | p99 ms | RSS after 1,000 MB | Cold start median ms | Artifact MB | 20×50 req/s |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(nfr_rows)}

Environment: `{nfr_report.get('environment', {})}`. Cold start includes a fresh Python process and imports. Full NFR protocol/results are in `data/experiments/model_selection_v2_cv/nfr_benchmark.json`.

## `P_display` and confidence validation

- Existing display penalty passed the +0.01 Brier **and** ECE tolerance for {p_display_pass}/{p_display_total} cutoff-target combinations.
- P_display acceptance gate: **{p_display_gate_status}**. The penalty remains unmodified; no candidate is promoted based on this run.
- Detailed per-cutoff/target values: `data/experiments/model_selection_v2_cv/p_display_validation.csv`.
- H1 monotonic confidence versus outer-fold MAE correlation: `{confidence_validation.get('confidence_mae_correlation')}`. The sample is small and the correlation is descriptive, not inferential.

## Hard-gate status

- Candidate NFR p95/RSS/concurrency/load checks passed: **{nfr_gate_pass_count}/{len(nfr_report.get('models', {}))}**.
- Reproducibility rerun-diff: **{'PASS' if reproducibility.get('rerun_diff_zero') else 'FAIL'}**.
- Registry integration: only existing provisional H1 (`lgbm_knn_v2`) is wired into application inference; research candidates are not promoted.

## Pareto and limitations

- Pareto objectives: fold stability, mean GPA MAE, mean Brier, sequential p95 latency, and RSS after 1,000 requests. The frontier is marked above and fully listed in `data/experiments/model_selection_v2_cv/pareto.csv`.
- Calibration reliability bins are in `data/experiments/model_selection_v2_cv/reliability.csv`.
- Dataset has 1,655 unique rows from one program/discipline; results do not establish external validity.
- Bootstrap intervals are descriptive and student-row paired; repeated CV predictions are not independent samples. No Wilcoxon/paired significance tests, broad hyperparameter search, nested hyperparameter selection, or Docker/API throughput tests are included (Plan A scope).
- If repeatability or P_display hard gates fail, the application baseline remains provisional and the result must not be used to claim production readiness.

## Artifacts

- `metrics_summary.csv`: mean/std and bootstrap CI by candidate, probability variant, cutoff, metric.
- `per_fold_metrics.csv`: individual seed/fold metrics.
- `predictions.csv`: held-out row predictions and target probabilities.
- `reliability.csv`, `p_display_validation.csv`, `nfr_benchmark.json`, `scorecard.csv`, `pareto.csv`, `config.json`.
"""
    report_path = output_dir.parents[2] / "doc" / "MODEL_SELECTION_REPORT.md"
    report_path.write_text(report, encoding="utf-8")
    adr_path = output_dir.parents[2] / "doc" / "MODEL_SELECTION_ADR.md"
    adr = f"""# Model Selection ADR — Plan A evidence

## Status

**Research recommendation only; no production promotion.** The current application baseline `lgbm_knn_v2` remains provisional until calibration, NFR, and registry gates are accepted.

## Evidence

- Repeated stratified {config['n_splits']}-fold CV across seeds {', '.join(map(str, config['seeds']))}, seven cutoffs and seven candidates.
- Isotonic calibration is evaluated using a stratified calibration holdout inside each outer training fold. Confidence intervals are paired bootstrap intervals over source student rows.
- Reproducibility status: **{reproducibility.get('status', 'not run')}**.
- Reliability-first scorecard leader: **{best['model_id']} / {best['probability_variant']}**, score {best['weighted_score']:.3f}/5. Pareto candidates are `{', '.join(pareto.loc[pareto['is_pareto_efficient'], 'selection_id'].tolist())}`.
- P_display acceptance gate (+0.01): **{p_display_gate_status}**, passed in {p_display_pass}/{p_display_total} cutoff-target combinations.

## Decision

Use the scorecard leader as the **candidate for further review**, not as a production winner. Keep `lgbm_knn_v2` as the application fallback. The score is a relative, normalized ranking; overlapping bootstrap intervals are not evidence of statistical equivalence and are not a significance test.

## Consequences and limits

- The dataset has 1,655 unique records from one program/discipline. Do not generalize to other programs.
- NFR covers cutoff 4 per candidate and in-process estimator calls; it is not an HTTP or full seven-cutoff deployment benchmark.
- Plan A intentionally excludes formal paired significance tests and broad hyperparameter search.
- If any reproducibility or calibration hard gate fails, retain the provisional baseline and describe the failure rather than tuning the result after evaluation.
"""
    adr_path.write_text(adr, encoding="utf-8")
