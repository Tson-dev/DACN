from typing import Optional
from pydantic import BaseModel, Field


class ProfileResponse(BaseModel):
    profile_id: int
    student_code: str
    full_name: str
    sex: Optional[int] = None
    birth_place: Optional[str] = None
    academic_years: Optional[int] = None
    current_semester: Optional[int] = None
    gpa_to_date: Optional[float] = None
    transcript_completeness: Optional[float] = None

    class Config:
        from_attributes = True


class AdminProfileResponse(BaseModel):
    profile_id: int
    user_id: int
    student_code: str
    full_name: str
    sex: Optional[int] = None
    birth_place: Optional[str] = None
    academic_years: Optional[int] = None
    current_semester: Optional[int] = None

    class Config:
        from_attributes = True


class ProfileUpdate(BaseModel):
    student_code: str = Field(min_length=1)
    full_name: str = Field(min_length=1)
    sex: int = Field(ge=0, le=1)
    birth_place: str = Field(min_length=1, max_length=100)
    academic_years: int = Field(gt=0)
    current_semester: int = Field(ge=1, le=7)
