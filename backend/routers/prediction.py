from datetime import date, datetime, timezone
import logging
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.config import settings
from backend.models.prediction_history import PredictionHistory
from backend.schemas.common import StandardResponse
from backend.schemas.prediction import PredictionRequest, PredictionData, PredictionHistoryData
from backend.services.profile_service import get_profile_by_user_id
from backend.models.course_result import CourseResult

router = APIRouter(prefix="/api/predictions", tags=["predictions"])
logger = logging.getLogger(__name__)


def _get_today():
    return datetime.now(ZoneInfo(settings.TIMEZONE)).date()


@router.post("")
def create_prediction(body: PredictionRequest, request: Request, db: Session = Depends(get_db)):
    session = request.state.session
    user_id = session["user_id"]

    today = _get_today()
    latest = db.query(PredictionHistory).filter(
        PredictionHistory.user_id == user_id,
    ).order_by(PredictionHistory.created_at.desc()).first()
    if latest and latest.created_at:
        latest_time = latest.created_at
        if latest_time.tzinfo is None:
            latest_time = latest_time.replace(tzinfo=timezone.utc)
        elapsed = (datetime.now(timezone.utc) - latest_time).total_seconds()
        if elapsed < 60:
            retry_after = max(1, int(60 - elapsed))
            raise HTTPException(status_code=429, detail={
                "success": False,
                "message": "Prediction cooldown active.",
                "retry_after_seconds": retry_after,
            })

    profile = get_profile_by_user_id(db, user_id)
    if not profile:
        raise HTTPException(status_code=400, detail={"success": False, "message": "Student profile not found."})
    if profile.student_code == "PENDING":
        raise HTTPException(status_code=400, detail={"success": False, "message": "Student profile is incomplete. Please ask admin to update your profile."})

    cutoff = max(1, min(7, profile.current_semester or settings.DEFAULT_CUTOFF))
    rows = db.query(CourseResult).filter(CourseResult.profile_id == profile.profile_id).all()
    transcript = {row.course_code: row.grade for row in rows}

    try:
        from backend.ml.ml_service import ml_service
        predicted_gpa, probability, similar_count, details = ml_service.predict(
            profile, body.target_gpa, cutoff=cutoff, transcript=transcript
        )
    except (RuntimeError, FileNotFoundError):
        logger.exception("Prediction service is unavailable for user_id=%s", user_id)
        raise HTTPException(status_code=503, detail={"success": False, "message": "Prediction service temporarily unavailable"})
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"success": False, "message": str(exc)})

    record = PredictionHistory(
        user_id=user_id,
        target_gpa=body.target_gpa,
        predicted_gpa=round(predicted_gpa, 2),
        success_probability=round(probability, 1),
        adjusted_probability=details["adjusted_probability"],
        confidence=details["confidence"],
        semesters_completed=cutoff,
        missing_semesters=8 - cutoff,
        similar_student_count=similar_count,
        model_id=details["model_id"],
        model_version=details["model_version"],
        feature_version=details["feature_version"],
        prediction_date=today,
    )
    db.add(record)
    db.commit()

    return StandardResponse(
        success=True,
        data=PredictionData(
            predicted_gpa=round(predicted_gpa, 2),
            target_gpa=body.target_gpa,
            success_probability=round(probability, 1),
            similar_student_count=similar_count,
            semesters_completed=cutoff,
            missing_semesters=8 - cutoff,
            confidence=details["confidence"],
            adjusted_probability=details["adjusted_probability"],
            model_id=details["model_id"],
            model_version=details["model_version"],
            warning="; ".join(details["warnings"]) if details["warnings"] else None,
        ).model_dump(),
    )


@router.get("/today")
def get_today_prediction(request: Request, db: Session = Depends(get_db)):
    session = request.state.session
    user_id = session["user_id"]
    today = _get_today()

    record = db.query(PredictionHistory).filter(
        PredictionHistory.user_id == user_id,
        PredictionHistory.prediction_date == today,
    ).first()

    if not record:
        return StandardResponse(success=True, data=None)

    return StandardResponse(
        success=True,
        data=PredictionHistoryData(
            predicted_gpa=record.predicted_gpa,
            target_gpa=record.target_gpa,
            success_probability=record.success_probability,
            similar_student_count=record.similar_student_count,
            semesters_completed=record.semesters_completed,
            missing_semesters=record.missing_semesters,
            confidence=record.confidence,
            adjusted_probability=record.adjusted_probability,
            model_id=record.model_id,
            model_version=record.model_version,
            prediction_date=record.prediction_date.isoformat(),
        ).model_dump(),
    )


@router.get("/history")
def get_prediction_history(request: Request, db: Session = Depends(get_db)):
    session = request.state.session
    user_id = session["user_id"]

    records = db.query(PredictionHistory).filter(
        PredictionHistory.user_id == user_id,
    ).order_by(PredictionHistory.prediction_date.desc()).all()

    data = [
        PredictionHistoryData(
            predicted_gpa=r.predicted_gpa,
            target_gpa=r.target_gpa,
            success_probability=r.success_probability,
            similar_student_count=r.similar_student_count,
            semesters_completed=r.semesters_completed,
            missing_semesters=r.missing_semesters,
            confidence=r.confidence,
            adjusted_probability=r.adjusted_probability,
            model_id=r.model_id,
            model_version=r.model_version,
            prediction_date=r.prediction_date.isoformat(),
        ).model_dump()
        for r in records
    ]

    return StandardResponse(success=True, data=data)
