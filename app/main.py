from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.config import settings
from app.database import init_db
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.security.rate_limit import limiter
from app.ml.classifier import load_classifier
from app.routers import auth, health, predict, conversations, classify, faq

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    app.state.classifier = load_classifier()
    yield

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "API para classificação de intenções e suporte médico. "
        "Inclui proteções contra BOLA, Rate Limiting e cabeçalhos de "
        "segurança padrão OWASP."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(SlowAPIMiddleware)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(faq.router)
app.include_router(predict.router)
app.include_router(classify.router)
app.include_router(conversations.router)
