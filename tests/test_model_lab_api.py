from fastapi.testclient import TestClient

from backend.main import app
from backend.ml.ml_service import ml_service


client = TestClient(app)
ml_service.load()


def test_model_lab_requires_authentication():
    response = client.get("/api/dev/model-lab/models")
    assert response.status_code in (401, 403)


def test_model_lab_unknown_model_is_whitelisted():
    login = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert login.status_code == 200
    response = client.post("/api/dev/model-lab/predict", json={
        "model_id": "unknown",
        "transcript": {"FE_TM_1": 2.0},
        "cutoff": 4,
        "target_gpa": 3.0,
    })
    assert response.status_code == 400


def test_model_lab_predict_no_history():
    login = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert login.status_code == 200
    response = client.post("/api/dev/model-lab/predict", json={
        "model_id": "lgbm_knn_v2",
        "transcript": {"FE_TM_1": 2.0},
        "cutoff": 4,
        "target_gpa": 3.0,
    })
    assert response.status_code == 200
