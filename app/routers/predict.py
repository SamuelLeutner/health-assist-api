from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlmodel import Session

from app.database import get_db
from app.models.prediction_log import PredictionLog
from app.models.user import User
from app.schemas.predict import PredictionLogResponse, PredictRequest, PredictResponse
from app.security.jwt import get_current_user
from app.security.rate_limit import limiter

router = APIRouter(prefix="/predict", tags=["Predição e Triagem"])

PREDICT_RATE_LIMIT = "30/minute"


@router.post(
    "/",
    response_model=PredictResponse,
    summary="Realiza a predição de triagem clínica com base nos sintomas",
    responses={
        200: {
            "description": "Predição realizada com sucesso.",
            "content": {
                "application/json": {
                    "example": {
                        "status": "success",
                        "triage_category": "Urgência Moderada",
                        "confidence": 0.95,
                        "message": "Predição realizada com sucesso.",
                    }
                }
            },
        },
        401: {"description": "Token JWT ausente, expirado ou inválido."},
        422: {"description": "Dados de entrada inválidos (validação do Pydantic falhou)."},
        429: {"description": "Limite de requisições excedido (Rate Limit)."},
    },
)
@limiter.limit(PREDICT_RATE_LIMIT)
def predict_triage(
    request: Request,
    payload: PredictRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    clf = request.app.state.classifier
    probas = clf.predict_proba([payload.symptoms_description])[0]
    classes = [str(c) for c in clf.classes_]
    best = int(probas.argmax())
    intent = classes[best]
    confidence = round(float(probas[best]), 4)

    db.add(PredictionLog(
        user_id=current_user.id,
        input_data=payload.symptoms_description,
        prediction_result=intent,
    ))
    db.commit()

    return PredictResponse(
        status="success",
        triage_category=intent,
        confidence=confidence,
        message="Classificação realizada com o modelo treinado.",
    )

@router.get(
    "/{log_id}",
    response_model=PredictionLogResponse,
    summary="Consulta um log de predição do usuário autenticado",
    responses={
        401: {"description": "Token JWT ausente, expirado ou inválido."},
        404: {"description": "Log inexistente ou pertencente a outro usuário (BOLA)."},
    },
)
def get_prediction_log(
    log_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    log = db.get(PredictionLog, log_id)

    if log is None or log.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prediction log not found",
        )

    return log