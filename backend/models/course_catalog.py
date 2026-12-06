from sqlalchemy import Boolean, Column, Integer, String

from backend.database import Base


class CourseCatalog(Base):
    __tablename__ = "course_catalog"

    course_code = Column(String(50), primary_key=True)
    course_name = Column(String(200), nullable=False)
    semester = Column(Integer, nullable=False)
    course_group = Column(String(20), nullable=False)
    is_prediction_feature = Column(Boolean, nullable=False, default=True)
    description = Column(String(500), nullable=True)
