from fastapi import APIRouter, Depends, Request

from app.security.jwt import get_current_user  
from app.schemas.classify import ClassifyRequest, ClassifyResponse

router = APIRouter(prefix="/classify", tags=["Classification"])


@router.post("", response_model=ClassifyResponse)
def classify_intent(
    payload: ClassifyRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    pipeline = request.app.state.classifier
    probas = pipeline.predict_proba([payload.text])[0]
    classes = [str(c) for c in pipeline.classes_]
    prob_map = {c: round(float(p), 4) for c, p in zip(classes, probas)}
    intent = max(prob_map, key=prob_map.get)
    return ClassifyResponse(
        intent=intent,
        confidence=prob_map[intent],
        probabilities=prob_map,
    )