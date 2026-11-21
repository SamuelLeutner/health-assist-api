import hashlib
import os
import joblib

from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

MODEL_PATH = Path(__file__).resolve().parents[2] / "modelo" / "modelo.pkl"


def load_classifier():
    expected = os.environ.get("MODEL_SHA256")
    if not expected:
        raise RuntimeError("Defina MODEL_SHA256 no ambiente antes de iniciar a API.")

    digest = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()
    if digest != expected.strip().lower():
        raise RuntimeError("Hash do modelo não confere com MODEL_SHA256.")

    clf = joblib.load(MODEL_PATH)
    if not hasattr(clf, "predict_proba"):
        raise RuntimeError("O modelo precisa expor predict_proba.")
    return clf