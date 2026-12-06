from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint

from backend.database import Base


class CourseResult(Base):
    __tablename__ = "course_result"
    __table_args__ = (UniqueConstraint("profile_id", "course_code", name="uq_profile_course"),)

    result_id = Column(Integer, primary_key=True, autoincrement=True)
    profile_id = Column(Integer, ForeignKey("student_profile.profile_id", ondelete="CASCADE"), nullable=False)
    course_code = Column(String(50), ForeignKey("course_catalog.course_code"), nullable=False)
    grade = Column(Float, nullable=True)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
