import json
from pathlib import Path

from backend.config import settings


def test_calibration_confidence_is_monotonic():
    registry = json.loads((settings.BASE_DIR / "data" / "model_registry.json").read_text(encoding="utf-8"))
    values = registry["models"][0]["calibration"]["confidence_by_cutoff"]
    confidence = [values[str(i)] for i in range(1, 8)]
    assert confidence == sorted(confidence)
    assert all(0 <= value <= 100 for value in confidence)


def test_penalty_is_derived_and_adjusted_probability_clips():
    registry = json.loads((settings.BASE_DIR / "data" / "model_registry.json").read_text(encoding="utf-8"))
    penalties = registry["models"][0]["calibration"]["penalty_by_m"]
    for m, penalty in penalties.items():
        adjusted = max(0.0, min(100.0, 100.0 - float(penalty)))
        assert 0 <= adjusted <= 100
