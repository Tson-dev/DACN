from typing import Dict, Optional

from pydantic import BaseModel, Field
from backend.config import settings


class ProfileLab(BaseModel):
    sex: Optional[int] = Field(default=None, ge=0, le=1)
    birth_place: Optional[str] = Field(default=None, max_length=100)
    academic_years: Optional[int] = Field(default=None, gt=0)


class PredictLabRequest(BaseModel):
    model_id: str
    profile: ProfileLab = Field(default_factory=ProfileLab)
    transcript: Dict[str, Optional[float]] = Field(default_factory=dict)
    cutoff: int = Field(default=settings.DEFAULT_CUTOFF, ge=1, le=7)
    target_gpa: float = Field(default=3.0, gt=0, le=4.0)
    include_neighbors: bool = True


class SweepLabRequest(BaseModel):
    model_id: str
    profile: ProfileLab = Field(default_factory=ProfileLab)
    transcript: Dict[str, Optional[float]] = Field(default_factory=dict)
    cutoff: int = Field(default=settings.DEFAULT_CUTOFF, ge=1, le=7)
    sweep: dict


class CutoffSweepLabRequest(BaseModel):
    model_id: str
    profile: ProfileLab = Field(default_factory=ProfileLab)
    transcript: Dict[str, Optional[float]] = Field(default_factory=dict)
    target_gpa: float = Field(gt=0, le=4.0)
    cutoffs: list[int] = Field(default=[1, 2, 3, 4, 5, 6, 7])


class CompareLabRequest(BaseModel):
    model_ids: list[str]
    profile: ProfileLab = Field(default_factory=ProfileLab)
    transcript: Dict[str, Optional[float]] = Field(default_factory=dict)
    target_gpa: float = Field(gt=0, le=4.0)
    cutoff: int = Field(default=4, ge=1, le=7)


class BenchmarkLabRequest(BaseModel):
    model_id: str
    iterations: int = Field(default=100, ge=1, le=1000)
