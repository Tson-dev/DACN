from sqlalchemy import Column, Integer, String, Float, ForeignKey

from backend.database import Base


class StudentProfile(Base):
    __tablename__ = "student_profile"

    profile_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("user.user_id"), unique=True, nullable=False)
    student_code = Column(String(20), unique=True, nullable=False)
    full_name = Column(String(100), nullable=False)
    sex = Column(Integer)
    birth_place = Column(String(100))
    academic_years = Column(Integer, default=4)
    current_semester = Column(Integer, default=4)
