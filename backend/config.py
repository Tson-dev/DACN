import os
from pathlib import Path


class Settings:
    BASE_DIR = Path(__file__).resolve().parent.parent
    DATABASE_DIR = BASE_DIR / os.getenv("DATA_DIR", "data")
    DATABASE_PATH = DATABASE_DIR / "app.db"
    DATABASE_URL = f"sqlite:///{DATABASE_PATH}"

    MODEL_PATH = DATABASE_DIR / "model_artifacts.pkl"
    MODEL_REGISTRY_PATH = BASE_DIR / "data" / "model_registry.json"
    PRODUCTION_MODEL_ID = os.getenv("PRODUCTION_MODEL_ID", "lgbm_knn_v2")
    DEFAULT_CUTOFF = int(os.getenv("DEFAULT_CUTOFF", "4"))
    DATASET_PATH = Path(os.getenv(
        "DATASET_PATH",
        BASE_DIR / "TrainingData" / "Dataset on determinants of cumulative academic per"
        / "repository" / "data" / "02_processed_dataset_harmonized_coded.xlsx",
    ))
    if not 1 <= DEFAULT_CUTOFF <= 7:
        raise ValueError("DEFAULT_CUTOFF must be between 1 and 7")

    SESSION_EXPIRY_HOURS = 24
    COOKIE_NAME = "session_id"
    COOKIE_MAX_AGE = SESSION_EXPIRY_HOURS * 3600

    PASSWORD_MIN_LENGTH = 6

    TARGET_GPA_MIN = 0.01
    TARGET_GPA_MAX = 4.0
    KNN_K = 50
    ENABLE_MODEL_LAB = os.getenv("ENABLE_MODEL_LAB", "true").lower() == "true"

    TIMEZONE = "Asia/Ho_Chi_Minh"

    DEFAULT_ADMIN_USERNAME = "admin"
    DEFAULT_ADMIN_PASSWORD = "admin123"


settings = Settings()
