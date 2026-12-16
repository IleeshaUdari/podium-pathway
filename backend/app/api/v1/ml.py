"""ML Model Card, validation metrics, and calibration endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from ml.config import MODEL_CARD_PATH
from ml.inference import load_metrics_report

router = APIRouter(prefix="/ml", tags=["Machine Learning"])


@router.get("/model-card")
def get_model_card() -> dict[str, Any]:
    metrics = load_metrics_report()
    card_md = MODEL_CARD_PATH.read_text(encoding="utf-8") if MODEL_CARD_PATH.exists() else ""
    return {
        "metrics": metrics,
        "model_card_markdown": card_md,
    }
