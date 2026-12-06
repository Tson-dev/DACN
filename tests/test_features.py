import math

import numpy as np
import pandas as pd

from backend.ml.features import build_feature_vector, validate_cutoff
from backend.ml.train import _feature_frame
from backend.ml.features import course_codes_through_cutoff, load_feature_spec


def test_cutoff_validation_rejects_eight():
    try:
        validate_cutoff(8)
        assert False, "cutoff 8 must be rejected"
    except ValueError:
        pass


def test_feature_vector_masks_future_courses():
    result = build_feature_vector(None, {"FE_TM_1": 2.0, "SM_AT_7": 4.0}, 1)
    assert "FE_TM_1" in result["active_courses"]
    assert "SM_AT_7" in result["ignored_courses"]
    assert all(not code.startswith("PI_") for code in result["active_courses"])
    assert len(result["vector"]) == len(result["feature_names"])


def test_real_zero_is_not_missing():
    result = build_feature_vector(None, {"FE_TM_1": 0.0}, 1)
    assert result["derived"]["missing_count"] == 6
    assert result["derived"]["failed_count"] == 1


def test_missing_course_is_nan_and_matches_training_feature_order():
    courses = course_codes_through_cutoff(1, load_feature_spec())
    transcript = {courses[0]: 2.0}
    runtime = build_feature_vector(None, transcript, 1)

    training_row = pd.DataFrame([{
        course: transcript.get(course, np.nan) for course in courses
    }])
    training_vector, training_names = _feature_frame(training_row, 1)

    assert math.isnan(runtime["vector"][1])
    assert runtime["feature_names"] == training_names
    np.testing.assert_allclose(
        runtime["vector"],
        training_vector[0],
        equal_nan=True,
    )
