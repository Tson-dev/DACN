import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.ml.evaluation import run_model_selection


if __name__ == "__main__":
    run_model_selection()
