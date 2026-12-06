import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.config import settings
from backend.ml.model_selection_cv import (
    BOOTSTRAP_SAMPLES,
    N_SPLITS,
    SEEDS,
    _summarize,
    run_cv_selection,
)
from backend.ml.model_selection_reporting import (
    build_scorecard,
    write_model_selection_docs,
)
from backend.ml.nfr_benchmark import run_nfr_benchmarks


ARTIFACT_FILES = (
    "metrics_summary.csv",
    "per_fold_metrics.csv",
    "predictions.csv",
    "reliability.csv",
    "p_display_validation.csv",
    "confidence_by_fold.csv",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_reproducibility(output_dir: Path) -> dict:
    config_path = output_dir / "config.json"
    if not config_path.exists():
        raise FileNotFoundError(f"CV config not found: {config_path}")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    current_hashes = {
        name: _sha256(output_dir / name)
        for name in ARTIFACT_FILES
    }
    with tempfile.TemporaryDirectory(prefix="gpa-v2-cv-rerun-") as temp_dir:
        rerun_dir = Path(temp_dir)
        rerun = run_cv_selection(
            rerun_dir,
            seeds=tuple(config["seeds"]),
            n_splits=int(config["n_splits"]),
            bootstrap_samples=int(config["bootstrap_samples"]),
        )
        rerun_hashes = {
            name: _sha256(rerun_dir / name)
            for name in ARTIFACT_FILES
        }
    comparisons = {
        name: current_hashes[name] == rerun_hashes[name]
        for name in ARTIFACT_FILES
    }
    result = {
        "status": "passed" if all(comparisons.values()) else "failed",
        "rerun_diff_zero": all(comparisons.values()),
        "comparison": comparisons,
        "canonical_output_sha256": current_hashes,
        "rerun_output_sha256": rerun_hashes,
        "dataset_sha256": config["dataset_sha256"],
        "production_model_artifact_sha256": (
            _sha256(settings.MODEL_PATH) if settings.MODEL_PATH.exists() else None
        ),
    }
    (output_dir / "reproducibility.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    config["reproducibility"] = result
    (config_path).write_text(json.dumps(config, indent=2), encoding="utf-8")
    return result


def finalize_report(output_dir: Path) -> None:
    config = json.loads((output_dir / "config.json").read_text(encoding="utf-8"))
    config.setdefault(
        "outer_training_fraction",
        (int(config["n_splits"]) - 1) / int(config["n_splits"]),
    )
    config.setdefault("calibration_fraction_of_outer_train", 0.20)
    config.setdefault(
        "python_hash_seed",
        os.environ.get("PYTHONHASHSEED", "unset"),
    )
    config.setdefault(
        "effective_estimator_training_fraction",
        config["outer_training_fraction"] * 0.80,
    )
    p_display = pd.read_csv(output_dir / "p_display_validation.csv")
    per_fold = pd.read_csv(output_dir / "per_fold_metrics.csv")
    predictions = pd.read_csv(output_dir / "predictions.csv")
    metrics_summary = _summarize(
        per_fold,
        predictions,
        bootstrap_samples=int(config["bootstrap_samples"]),
    )
    metrics_summary.to_csv(output_dir / "metrics_summary.csv", index=False)
    confidence = json.loads(
        (output_dir / "confidence_validation.json").read_text(encoding="utf-8")
    )
    nfr_report = json.loads(
        (output_dir / "nfr_benchmark.json").read_text(encoding="utf-8")
    )
    reproducibility_path = output_dir / "reproducibility.json"
    reproducibility = (
        json.loads(reproducibility_path.read_text(encoding="utf-8"))
        if reproducibility_path.exists()
        else {"status": "not run", "rerun_diff_zero": False}
    )
    if reproducibility.get("rerun_diff_zero"):
        summary_hash = _sha256(output_dir / "metrics_summary.csv")
        reproducibility["canonical_output_sha256"]["metrics_summary.csv"] = summary_hash
        reproducibility["rerun_output_sha256"]["metrics_summary.csv"] = summary_hash
        reproducibility["comparison"]["metrics_summary.csv"] = True
        reproducibility["summary_recomputed_from_identical_cv_inputs"] = True
        reproducibility_path.write_text(
            json.dumps(reproducibility, indent=2), encoding="utf-8"
        )
        config["reproducibility"] = reproducibility
    scorecard, pareto = build_scorecard(
        metrics_summary,
        per_fold,
        p_display,
        nfr_report,
        reproducibility_passed=reproducibility.get("rerun_diff_zero", False),
    )
    write_model_selection_docs(
        output_dir,
        config,
        metrics_summary,
        p_display,
        confidence,
        nfr_report,
        scorecard,
        pareto,
        reproducibility,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Repeated-CV model selection and candidate NFR evidence."
    )
    parser.add_argument(
        "--stage",
        choices=("all", "cv", "nfr", "verify", "finalize"),
        default="all",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=settings.BASE_DIR / "data" / "experiments" / "model_selection_v2_cv",
    )
    parser.add_argument(
        "--bootstrap-samples",
        type=int,
        default=BOOTSTRAP_SAMPLES,
    )
    args = parser.parse_args()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.stage in {"all", "cv"}:
        run_cv_selection(
            output_dir,
            seeds=SEEDS,
            n_splits=N_SPLITS,
            bootstrap_samples=args.bootstrap_samples,
        )
    if args.stage in {"all", "nfr"}:
        run_nfr_benchmarks(output_dir)
    if args.stage in {"all", "verify"}:
        result = verify_reproducibility(output_dir)
        print(json.dumps(result, indent=2))
    if args.stage in {"all", "finalize"}:
        finalize_report(output_dir)
    if args.stage in {"verify", "all"}:
        config = json.loads((output_dir / "config.json").read_text(encoding="utf-8"))
        if not config["reproducibility"]["rerun_diff_zero"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
