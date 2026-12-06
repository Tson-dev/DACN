import json
import math
import os
import time

import psutil

from backend.config import settings
from backend.ml.features import load_feature_spec, validate_cutoff
from backend.ml.ml_service import ml_service


class ModelLabService:
    def __init__(self):
        self.registry_path = settings.MODEL_REGISTRY_PATH

    def _registry(self) -> dict:
        if not self.registry_path.exists():
            return {"production_model_id": None, "models": []}
        return json.loads(self.registry_path.read_text(encoding="utf-8"))

    def whitelist(self, model_id: str) -> dict:
        for model in self._registry()["models"]:
            if model["model_id"] == model_id:
                return model
        raise ValueError("Unknown or unapproved model_id")

    def models(self) -> list[dict]:
        return self._registry()["models"]

    def _validate_transcript(self, transcript: dict, cutoff: int) -> None:
        validate_cutoff(cutoff)
        courses = {
            course["course_code"]: course
            for course in load_feature_spec()["courses"]
        }
        for course_code, grade in transcript.items():
            course = courses.get(course_code)
            if course is None:
                raise ValueError(f"Unknown course: {course_code}")
            if grade is not None and (
                not math.isfinite(float(grade)) or not 0 <= float(grade) <= 4
            ):
                raise ValueError(f"Grade for {course_code} must be between 0 and 4")

    def predict(self, model_id: str, profile: dict, transcript: dict, cutoff: int, target_gpa: float) -> dict:
        self.whitelist(model_id)
        self._validate_transcript(transcript, cutoff)
        if not ml_service.loaded or ml_service.metadata.get("model_id") != model_id:
            raise ValueError(f"Model runtime is not loaded: {model_id}")
        class ProfileProxy:
            current_semester = cutoff
        predicted, probability, neighbors, details = ml_service.predict(
            ProfileProxy(), target_gpa, cutoff=cutoff, transcript=transcript
        )
        return {
            "model_id": model_id,
            "predicted_gpa": round(predicted, 4),
            "target_gpa": target_gpa,
            "success_probability": round(probability, 2),
            "confidence": details["confidence"],
            "adjusted_probability": details["adjusted_probability"],
            "semesters_completed": cutoff,
            "missing_semesters": 8 - cutoff,
            "penalty": details["penalty"],
            "similar_student_count": neighbors,
            "neighbors": details["neighbors"],
            "feature_names": details["feature_names"],
            "feature_vector": details["feature_vector"],
            "derived": details["derived"],
            "warnings": details["warnings"],
        }

    def sweep(self, model_id: str, profile: dict, transcript: dict, cutoff: int, sweep: dict) -> dict:
        feature = sweep.get("feature", "target_gpa")
        if not isinstance(feature, str):
            raise ValueError("feature must be target_gpa or course:<course_code>")
        start = float(sweep.get("from", 0.01))
        end = float(sweep.get("to", 4.0))
        step = float(sweep.get("step", 0.05))
        if not all(math.isfinite(value) for value in (start, end, step)) or step <= 0 or start > end:
            raise ValueError("sweep range and step must be finite, positive, and ordered")
        if feature == "target_gpa":
            if not 0.01 <= start <= 4 or not 0.01 <= end <= 4:
                raise ValueError("target_gpa sweep values must be between 0.01 and 4")
        elif feature.startswith("course:"):
            course_code = feature.split(":", 1)[1]
            courses = {course["course_code"]: course for course in load_feature_spec()["courses"]}
            course = courses.get(course_code)
            if course is None or int(course["semester"]) > validate_cutoff(cutoff):
                raise ValueError("course sweep must select a known course at or before the cutoff")
            if not 0 <= start <= 4 or not 0 <= end <= 4:
                raise ValueError("course grades must be between 0 and 4")
        else:
            raise ValueError("feature must be target_gpa or course:<course_code>")
        point_count = int(math.floor((end - start) / step + 1e-9)) + 1
        if point_count > 200:
            raise ValueError("sweep cannot exceed 200 points")

        points = []
        for index in range(point_count):
            value = start + index * step
            if feature == "target_gpa":
                result = self.predict(model_id, profile, transcript, cutoff, value)
            elif feature.startswith("course:"):
                course_code = feature.split(":", 1)[1]
                modified = dict(transcript)
                modified[course_code] = value
                result = self.predict(model_id, profile, modified, cutoff, float(profile.get("target_gpa", 3.0)))
            points.append({"x": round(value, 4), "result": result})
        return {"points": points, "count": len(points)}

    def cutoff_sweep(self, model_id: str, profile: dict, transcript: dict, target_gpa: float, cutoffs: list[int]) -> dict:
        self.whitelist(model_id)
        return {"points": [
            {"cutoff": cutoff, **self.predict(model_id, profile, transcript, cutoff, target_gpa)}
            for cutoff in cutoffs if 1 <= cutoff <= 7
        ]}

    def compare(self, model_ids: list[str], profile: dict, transcript: dict, cutoff: int, target_gpa: float) -> dict:
        if not model_ids:
            raise ValueError("At least one model_id is required")
        results = []
        for model_id in model_ids:
            result = self.predict(model_id, profile, transcript, cutoff, target_gpa)
            results.append(result)
        return {"results": results}

    def benchmark(self, model_id: str, iterations: int) -> dict:
        self.whitelist(model_id)
        if not ml_service.loaded or ml_service.metadata.get("model_id") != model_id:
            raise ValueError(f"Model runtime is not loaded: {model_id}")
        empty_profile = type("ProfileProxy", (), {"current_semester": 4})()
        latencies = []
        for _ in range(iterations):
            started = time.perf_counter()
            ml_service.predict(empty_profile, 3.0, cutoff=4, transcript={})
            latencies.append((time.perf_counter() - started) * 1000)
        latencies.sort()
        p50 = latencies[int(0.50 * (len(latencies) - 1))]
        p95 = latencies[int(0.95 * (len(latencies) - 1))]
        p99 = latencies[int(0.99 * (len(latencies) - 1))]
        artifact = settings.MODEL_PATH
        size_mb = artifact.stat().st_size / (1024 * 1024) if artifact.exists() else 0
        return {
            "latency_ms": {"p50": round(p50, 3), "p95": round(p95, 3), "p99": round(p99, 3)},
            "ram_mb": round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 3),
            "artifact_size_mb": round(size_mb, 3),
        }

    def presets(self) -> dict:
        courses = json.loads((settings.BASE_DIR / "data" / "course_catalog.json").read_text(encoding="utf-8"))["courses"]
        return {
            "presets": [
                {"name": "all_min", "transcript": {c["course_code"]: 0.0 for c in courses if c["semester"] <= 4}},
                {"name": "all_max", "transcript": {c["course_code"]: 4.0 for c in courses if c["semester"] <= 4}},
                {"name": "at_risk", "transcript": {c["course_code"]: 1.5 for c in courses if c["semester"] <= 4}},
            ]
        }


model_lab_service = ModelLabService()
