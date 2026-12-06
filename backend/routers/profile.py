from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.config import settings
from backend.schemas.common import StandardResponse
from backend.schemas.profile import ProfileResponse
from backend.services.profile_service import get_profile_by_user_id
from backend.models.course_result import CourseResult
from sqlalchemy import text

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("/me")
def get_my_profile(request: Request, db: Session = Depends(get_db)):
    session = request.state.session
    profile = get_profile_by_user_id(db, session["user_id"])
    if not profile:
        raise HTTPException(status_code=404, detail={"success": False, "message": "Student profile not found"})

    cutoff = profile.current_semester or settings.DEFAULT_CUTOFF
    cutoff = max(1, min(7, cutoff))
    rows = db.query(CourseResult).filter(CourseResult.profile_id == profile.profile_id).all()
    transcript = {row.course_code: row.grade for row in rows}
    grades = [
        grade for code, grade in transcript.items()
        if grade is not None
        and code.rsplit("_", 1)[-1].isdigit()
        and int(code.rsplit("_", 1)[-1]) <= cutoff
    ]
    gpa_to_date = sum(grades) / len(grades) if grades else None
    active_count = len([code for code in transcript if code.rsplit("_", 1)[-1].isdigit() and int(code.rsplit("_", 1)[-1]) <= cutoff])
    total_active = db.execute(
        text("SELECT COUNT(*) FROM course_catalog WHERE semester <= :cutoff"),
        {"cutoff": cutoff},
    ).scalar()
    completeness = 100 * active_count / max(total_active or 1, 1)
    payload = ProfileResponse.model_validate(profile).model_dump()
    payload.update({
        "transcript": transcript,
        "gpa_to_date": round(gpa_to_date, 4) if gpa_to_date is not None else None,
        "transcript_completeness": round(completeness, 2),
    })
    return StandardResponse(
        success=True,
        data=payload,
    )
