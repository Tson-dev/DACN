from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Mapping


BASE_DIR = Path(__file__).resolve().parents[2]


def load_feature_spec() -> dict:
    path = BASE_DIR / "data" / "feature_spec_v2.json"
    if not path.exists():
        raise FileNotFoundError(f"Feature spec not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_cutoff(cutoff: int) -> int:
    cutoff = int(cutoff)
    if not 1 <= cutoff <= 7:
        raise ValueError("cutoff must be between 1 and 7")
    return cutoff


def course_codes_through_cutoff(cutoff: int, spec: dict | None = None) -> list[str]:
    cutoff = validate_cutoff(cutoff)
    spec = spec or load_feature_spec()
    catalog = spec["courses"]
    return [
        course["course_code"]
        for course in catalog
        if int(course["semester"]) <= cutoff and course["is_prediction_feature"]
    ]


def build_feature_vector(profile: Mapping | None, transcript: Mapping[str, float | None], cutoff: int) -> dict:
    cutoff = validate_cutoff(cutoff)
    spec = load_feature_spec()
    active_courses = course_codes_through_cutoff(cutoff, spec)
    all_courses = [course["course_code"] for course in spec["courses"]]

    grade_values = []
    missing_flags = []
    for code in active_courses:
        grade = transcript.get(code)
        if grade is None:
            grade_values.append(math.nan)
            missing_flags.append(1.0)
        else:
            grade_values.append(float(grade))
            missing_flags.append(0.0)

    present = [value for value, missing in zip(grade_values, missing_flags) if missing == 0]
    gpa_to_date = sum(present) / len(present) if present else None
    failed_count = sum(1 for value in present if value < 1.0)
    missing_count = sum(missing_flags)
    semester_means = {}
    for semester in range(1, cutoff + 1):
        values = [
            float(transcript[code])
            for code in active_courses
            if int(spec["course_by_code"][code]["semester"]) == semester
            and transcript.get(code) is not None
        ]
        if values:
            semester_means[semester] = sum(values) / len(values)
    trend = None
    if 1 in semester_means and cutoff in semester_means:
        trend = semester_means[cutoff] - semester_means[1]

    group_means = {}
    for group in ["GE", "FL", "FE", "SM", "SK", "PI"]:
        values = [
            float(transcript[code])
            for code in active_courses
            if spec["course_by_code"][code]["group"] == group
            and transcript.get(code) is not None
        ]
        if values:
            group_means[group] = sum(values) / len(values)

    vector = grade_values + missing_flags + [
        gpa_to_date if gpa_to_date is not None else math.nan,
        float(failed_count),
        float(missing_count),
        trend if trend is not None else math.nan,
        float(cutoff),
        float(8 - cutoff),
    ]

    return {
        "vector": vector,
        "feature_names": active_courses + [f"{code}_missing" for code in active_courses] + [
            "gpa_to_date", "failed_count", "missing_count", "trend", "cutoff_i", "missing_semesters_m"
        ],
        "active_courses": active_courses,
        "ignored_courses": [code for code in all_courses if code not in active_courses],
        "derived": {
            "gpa_to_date": round(gpa_to_date, 4) if gpa_to_date is not None else None,
            "failed_count": failed_count,
            "missing_count": int(missing_count),
            "trend": round(trend, 4) if trend is not None else None,
        },
    }
