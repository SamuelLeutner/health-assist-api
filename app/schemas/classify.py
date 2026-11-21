from pydantic import BaseModel, Field


class ClassifyRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=1000)


class ClassifyResponse(BaseModel):
    intent: str
    confidence: float
    probabilities: dict[str, float]