from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.models.user import User
from app.security.jwt import get_current_user


'''
Esse arquivo de FAQ foi elaborado com auxilio do chatgpt modelo 6,
o modelo foi utilizado para elaboração das perguntas contidas no
arquivo.
'''

router = APIRouter(prefix="/faq", tags=["FAQ"])

CategoriaFAQ = Literal["classificacao", "conversas", "seguranca"]


class FAQItem(BaseModel):
    pergunta: str
    resposta: str


class FAQResponse(BaseModel):
    categoria: CategoriaFAQ
    itens: list[FAQItem]


FAQ = {
    "classificacao": [
        {
            "pergunta": "O que o HealthAssist classifica?",
            "resposta": (
                "O HealthAssist identifica a intenção de perguntas de saúde, "
                "como Diagnóstico ou Tratamento. A classificação não é um diagnóstico médico."
            ),
        },
        {
            "pergunta": "O que significa a confiança da classificação?",
            "resposta": (
                "É a probabilidade estimada pelo classificador para a intenção prevista. "
                "Não representa certeza clínica."
            ),
        },
    ],
    "conversas": [
        {
            "pergunta": "Como crio uma conversa?",
            "resposta": "Depois de entrar com sua conta, selecione Criar conversa e informe um nome.",
        },
        {
            "pergunta": "Como continuo uma conversa anterior?",
            "resposta": (
                "Entre com a mesma conta, liste ou pesquise as conversas pelo nome "
                "e selecione a desejada. O agente recupera o histórico salvo."
            ),
        },
    ],
    "seguranca": [
        {
            "pergunta": "Posso acessar conversas de outra conta?",
            "resposta": (
                "Não. A API de conversas exige autenticação JWT e verifica "
                "se a conversa pertence ao usuário autenticado."
            ),
        },
        {
            "pergunta": "O HealthAssist fornece diagnóstico ou prescrição?",
            "resposta": (
                "Não. A classificação de intenção não substitui "
                "avaliação, diagnóstico ou orientação de um profissional de saúde."
            ),
        },
    ],
}


@router.get("/{categoria}", response_model=FAQResponse)
def consultar_faq_categoria(
    categoria: CategoriaFAQ,
    current_user: User = Depends(get_current_user),
) -> FAQResponse:
    return FAQResponse(
        categoria=categoria,
        itens=[FAQItem(**item) for item in FAQ[categoria]],
    )

