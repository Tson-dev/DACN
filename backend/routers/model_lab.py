from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.models.course_catalog import CourseCatalog
from backend.schemas.common import StandardResponse
from backend.schemas.model_lab import (
    PredictLabRequest, SweepLabRequest, CutoffSweepLabRequest, CompareLabRequest, BenchmarkLabRequest
)
from backend.services.model_lab_service import model_lab_service

router = APIRouter(prefix="/api/dev/model-lab", tags=["model-lab"])


def _require(request: Request):
    if not settings.ENABLE_MODEL_LAB:
        raise HTTPException(status_code=404, detail={"success": False, "message": "Model Lab is disabled"})
    session = request.state.session
    if not session or session["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail={"success": False, "message": "Forbidden"})


@router.get("/models")
def get_models(request: Request):
    _require(request)
    return StandardResponse(success=True, data={"models": model_lab_service.models()})


@router.get("/models/{model_id}")
def get_model(model_id: str, request: Request):
    _require(request)
    try:
        return StandardResponse(success=True, data=model_lab_service.whitelist(model_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail={"success": False, "message": str(exc)})


@router.post("/predict")
def predict(body: PredictLabRequest, request: Request):
    _require(request)
    try:
        data = model_lab_service.predict(
            body.model_id, body.profile.model_dump(), body.transcript, body.cutoff, body.target_gpa
        )
        return StandardResponse(success=True, data=data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"success": False, "message": str(exc)})


@router.post("/sweep")
def sweep(body: SweepLabRequest, request: Request):
    _require(request)
    try:
        profile = body.profile.model_dump()
        profile["target_gpa"] = body.sweep.get("target_gpa", 3.0)
        data = model_lab_service.sweep(body.model_id, profile, body.transcript, body.cutoff, body.sweep)
        return StandardResponse(success=True, data=data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"success": False, "message": str(exc)})


@router.post("/cutoff-sweep")
def cutoff_sweep(body: CutoffSweepLabRequest, request: Request):
    _require(request)
    if len(set(body.cutoffs)) != len(body.cutoffs) or any(cutoff not in range(1, 8) for cutoff in body.cutoffs):
        raise HTTPException(status_code=422, detail={"success": False, "message": "cutoffs must be unique values from 1 to 7"})
    try:
        data = model_lab_service.cutoff_sweep(
            body.model_id, body.profile.model_dump(), body.transcript, body.target_gpa, body.cutoffs
        )
        return StandardResponse(success=True, data=data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"success": False, "message": str(exc)})


@router.post("/compare")
def compare(body: CompareLabRequest, request: Request):
    _require(request)
    try:
        data = model_lab_service.compare(
            body.model_ids, body.profile.model_dump(), body.transcript, body.cutoff, body.target_gpa
        )
        return StandardResponse(success=True, data=data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"success": False, "message": str(exc)})


@router.post("/benchmark")
def benchmark(body: BenchmarkLabRequest, request: Request):
    _require(request)
    try:
        data = model_lab_service.benchmark(body.model_id, body.iterations)
        return StandardResponse(success=True, data=data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"success": False, "message": str(exc)})


@router.get("/courses")
def courses(request: Request, db: Session = Depends(get_db)):
    _require(request)
    rows = db.query(CourseCatalog).order_by(CourseCatalog.semester, CourseCatalog.course_code).all()
    return StandardResponse(success=True, data={"courses": [
        {
            "course_code": r.course_code,
            "course_name": r.course_name,
            "semester": r.semester,
            "group": r.course_group,
            "is_prediction_feature": r.is_prediction_feature,
        }
        for r in rows
    ]})


@router.get("/presets")
def presets(request: Request):
    _require(request)
    return StandardResponse(success=True, data=model_lab_service.presets())
