from typing import Optional
from pydantic import BaseModel, Field

from backend.config import settings


class PredictionRequest(BaseModel):
    target_gpa: float = Field(gt=settings.TARGET_GPA_MIN, le=settings.TARGET_GPA_MAX)


class PredictionData(BaseModel):
    predicted_gpa: float
    target_gpa: float
    success_probability: float
    similar_student_count: int
    semesters_completed: Optional[int] = None
    missing_semesters: Optional[int] = None
    confidence: Optional[float] = None
    adjusted_probability: Optional[float] = None
    model_id: Optional[str] = None
    model_version: Optional[str] = None
    warning: Optional[str] = None


class PredictionHistoryData(PredictionData):
    prediction_date: str
