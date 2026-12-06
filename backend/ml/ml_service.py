import pickle
import logging
import json
from pathlib import Path

import numpy as np

from backend.config import settings
from backend.ml.features import build_feature_vector, validate_cutoff

logger = logging.getLogger(__name__)


def _prediction_warnings(cutoff: int, missing_count: int) -> list[str]:
    warnings = []
    if cutoff == 1:
        warnings.append("i=1: very limited information; interpret the result cautiously.")
    if 8 - cutoff >= 5:
        warnings.append("Many semesters remain missing; confidence is intentionally reduced.")
    if missing_count > 0:
        warnings.append(f"Transcript is missing {missing_count} course result(s) at the selected cutoff.")
    return warnings


class MLService:
    def __init__(self):
        self.model = None
        self.label_encoder_gender = None
        self.onehot_encoder_major = None
        self.knn_features_scaler = None
        self.knn_model = None
        self.historical_features = None
        self.historical_final_gpas = None
        self.feature_columns = None
        self.feature_cols_numeric = None
        self.version = "legacy"
        self.metadata = {}
        self.v2_models = {}
        self.calibration = {}
        self.loaded = False

    def _artifact_path(self) -> Path:
        if not settings.MODEL_REGISTRY_PATH.exists():
            return settings.MODEL_PATH
        registry = json.loads(settings.MODEL_REGISTRY_PATH.read_text(encoding="utf-8"))
        registered_model = next(
            (
                model for model in registry.get("models", [])
                if model.get("model_id") == settings.PRODUCTION_MODEL_ID
            ),
            None,
        )
        if registered_model is None:
            raise ValueError(f"Production model is not registered: {settings.PRODUCTION_MODEL_ID}")
        artifact = (settings.BASE_DIR / registered_model["artifact"]).resolve()
        try:
            artifact.relative_to(settings.BASE_DIR.resolve())
        except ValueError as exc:
            raise ValueError("Model artifact path must be inside the project directory") from exc
        return artifact

    def load(self):
        artifact_path = self._artifact_path()
        if not artifact_path.exists():
            raise FileNotFoundError(f"Model artifacts not found at {artifact_path}. Run training first.")

        with open(artifact_path, "rb") as f:
            artifacts = pickle.load(f)

        if artifacts.get("format") == "v2_cutoff":
            self.version = artifacts.get("model_version", "v2")
            self.metadata = artifacts.get("metadata", {})
            if self.metadata.get("model_id") != settings.PRODUCTION_MODEL_ID:
                raise ValueError("Artifact model_id does not match PRODUCTION_MODEL_ID")
            self.v2_models = artifacts["cutoff_models"]
            self.calibration = artifacts["calibration"]
            self.loaded = True
            logger.info("V2 cutoff-aware ML artifacts loaded")
            return

        self.model = artifacts["model"]
        self.label_encoder_gender = artifacts["label_encoder_gender"]
        self.onehot_encoder_major = artifacts["onehot_encoder_major"]
        self.knn_features_scaler = artifacts["knn_features_scaler"]
        self.knn_model = artifacts["knn_model"]
        self.historical_features = artifacts["historical_features"]
        self.historical_final_gpas = artifacts["historical_final_gpas"]
        self.feature_columns = artifacts["feature_columns"]
        self.feature_cols_numeric = artifacts["feature_cols_numeric"]
        self.loaded = True
        logger.info("ML model loaded successfully")

    def _encode_features(self, profile) -> np.ndarray:
        import pandas as pd
        gender_enc = self.label_encoder_gender.transform([profile.gender])[0] if profile.gender else 0

        major_df = pd.DataFrame({"Major": [profile.major or "Unknown"]})
        major_arr = self.onehot_encoder_major.transform(major_df)[0]

        numeric = np.array([
            profile.age or 0,
            profile.attendance_percentage or 0,
            profile.study_hours_per_day or 0,
            profile.sleep_hours_per_day or 0,
            profile.social_hours_per_week or 0,
            profile.previous_cgpa or 0,
        ])

        return np.hstack([numeric, [gender_enc], major_arr])

    def predict(self, profile, target_gpa: float, cutoff: int | None = None, transcript: dict | None = None) -> tuple[float, float, int, dict]:
        if not self.loaded:
            raise RuntimeError("ML model not loaded")

        if self.v2_models:
            cutoff = validate_cutoff(
                cutoff or getattr(profile, "current_semester", None) or settings.DEFAULT_CUTOFF
            )
            result = build_feature_vector(profile, transcript or {}, cutoff)
            model_payload = self.v2_models[str(cutoff)]
            vector = np.asarray([result["vector"]], dtype=float)
            imputed = model_payload["imputer"].transform(vector)
            predicted = float(model_payload["model"].predict(imputed)[0])
            predicted = min(3.480769231, max(0.0, predicted))
            distances, historical = model_payload["knn_model"].kneighbors(
                model_payload["knn_scaler"].transform(imputed),
                return_distance=True,
            )
            distances = distances[0]
            historical = historical[0]
            total = len(historical)
            if total:
                neighbor_gpas = model_payload["historical_gpas"][historical]
                meeting_target = int(np.sum(neighbor_gpas >= target_gpa))
                probability = meeting_target / total * 100
            else:
                neighbor_gpas = np.array([], dtype=float)
                probability = 50.0

            confidence_by_cutoff = self.calibration["confidence_by_cutoff"]
            penalty_by_m = self.calibration["penalty_by_m"]
            missing_semesters = 8 - cutoff
            confidence = float(confidence_by_cutoff[str(cutoff)])
            penalty = float(penalty_by_m[str(missing_semesters)])
            adjusted = min(100.0, max(0.0, probability - penalty))
            details = {
                "semesters_completed": cutoff,
                "missing_semesters": missing_semesters,
                "confidence": round(confidence, 2),
                "adjusted_probability": round(adjusted, 2),
                "penalty": round(penalty, 2),
                "model_id": self.metadata.get("model_id", "lgbm_knn_v2"),
                "model_version": self.version,
                "feature_version": "v2_cutoff",
                "derived": result["derived"],
                "feature_names": result["feature_names"],
                "feature_vector": [
                    float(value) if np.isfinite(value) else None
                    for value in result["vector"]
                ],
                "neighbors": [
                    {"distance": float(distance), "gpa": float(gpa)}
                    for distance, gpa in zip(distances, neighbor_gpas)
                ],
                "warnings": _prediction_warnings(cutoff, result["derived"]["missing_count"]),
            }
            return predicted, probability, total, details

        features = self._encode_features(profile)
        predicted_gpa = float(self.model.predict([features])[0])

        scaled = self.knn_features_scaler.transform([features])
        distances, indices = self.knn_model.kneighbors(scaled)

        similar_gpas = self.historical_final_gpas[indices[0]]
        meeting_target = int(np.sum(similar_gpas >= target_gpa))
        total = len(similar_gpas)

        probability = (meeting_target / total * 100) if total > 0 else 50.0

        return predicted_gpa, probability, total, {
            "semesters_completed": getattr(profile, "current_semester", 4) or 4,
            "missing_semesters": 8 - (getattr(profile, "current_semester", 4) or 4),
            "confidence": 50.0,
            "adjusted_probability": probability,
            "penalty": 0.0,
            "model_id": "legacy",
            "model_version": "legacy",
            "feature_version": "legacy",
            "derived": {},
            "warnings": ["Legacy model fallback; use the V2 training artifact for cutoff-aware results."],
        }


ml_service = MLService()
