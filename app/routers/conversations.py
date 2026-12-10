import hashlib

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.database import get_db
from app.models.conversation import Conversation
from app.models.user import User
from app.security.jwt import get_current_user

'''
Esse arquivo foi gerado usando chatgpt modelo 6, fiz a análise do código atual do projeto
em conjunto com o modelo, ele gerou algo próximo da implementação atual para esse arquivo,
porém fazendo uso apenas do uuid4().hex como id da conversa, solicitei a implementação de um
uuid gerado apartir do nome da conversa e id do usuário pois permitiria tanto uma maior segurança
como também a facilidade para o usuário encontrar suas conversas.
'''

router = APIRouter(prefix="/conversations", tags=["Conversas"])


class ConversationCreate(BaseModel):
    nome: str = Field(min_length=1, max_length=100)


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    nome: str


def gerar_id_conversa(nome: str, user_id: int) -> str:
    nome_normalizado = " ".join(nome.split()).casefold()
    conteudo = f"{user_id}:{nome_normalizado}"
    return hashlib.sha256(conteudo.encode("utf-8")).hexdigest()


def buscar_conversa(conversa_id: str, user_id: int, db: Session) -> Conversation:
    conversa = db.exec(
        select(Conversation).where(
            Conversation.id == conversa_id,
            Conversation.user_id == user_id,
        )
    ).first()

    if conversa is None:
        raise HTTPException(status_code=404, detail="Conversa não encontrada")

    return conversa


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def criar_conversa(
    dados: ConversationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    nome = " ".join(dados.nome.split())
    if not nome:
        raise HTTPException(status_code=422, detail="Informe um nome para a conversa")

    conversa_id = gerar_id_conversa(nome, current_user.id)
    if db.get(Conversation, conversa_id) is not None:
        raise HTTPException(status_code=409, detail="Já existe uma conversa com esse nome")

    conversa = Conversation(id=conversa_id, nome=nome, user_id=current_user.id)
    db.add(conversa)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Já existe uma conversa com esse nome")
    db.refresh(conversa)
    return conversa


@router.get("", response_model=list[ConversationResponse])
def listar_conversas(
    busca: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversas = db.exec(
        select(Conversation).where(Conversation.user_id == current_user.id)
    ).all()

    if busca and busca.strip():
        termo = busca.strip().casefold()
        conversas = [c for c in conversas if termo in c.nome.casefold()]

    return conversas


@router.get("/{conversa_id}", response_model=ConversationResponse)
def consultar_conversa(
    conversa_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return buscar_conversa(conversa_id, current_user.id, db)

