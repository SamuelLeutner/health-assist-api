import asyncio
import os
from getpass import getpass
from pathlib import Path

import httpx
from openai import AsyncOpenAI
from agents import (
    Agent, ModelSettings, Runner, SQLiteSession, function_tool,
    OpenAIChatCompletionsModel, set_tracing_disabled,
)
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from typing import Literal

load_dotenv()

API_BASE_URL = os.environ["API_BASE_URL"].rstrip("/")
API_USERNAME = ""
API_PASSWORD = ""

_token: str | None = None

BANCO_CONVERSAS = Path(__file__).resolve().parent / "conversas.db"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("Defina GEMINI_API_KEY no .env.")

set_tracing_disabled(True)

cliente_gemini = AsyncOpenAI(
    api_key=GEMINI_API_KEY,
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
)

class ConsultaFAQInput(BaseModel):
    categoria: Literal["classificacao", "conversas", "seguranca"] = Field(description="Categoria da FAQ: classificacao, conversas ou seguranca.")

def get_jwt_token(force: bool = False) -> str:
    global _token

    if not API_USERNAME or not API_PASSWORD:
        raise RuntimeError("Faça login antes de usar o agente.")

    if _token is None or force:
        resp = httpx.post(
            f"{API_BASE_URL}/auth/token",
            data={"username": API_USERNAME, "password": API_PASSWORD},
            timeout=10.0,
        )
        resp.raise_for_status()
        _token = resp.json()["access_token"]

    return _token


@function_tool
def classify_user_intent(text: str) -> dict:
    """Classifica a intenção da mensagem do paciente usando o endpoint /classify."""
    for tentativa in range(2):
        resp = httpx.post(
            f"{API_BASE_URL}/classify",
            json={"text": text},
            headers={"Authorization": f"Bearer {get_jwt_token(force=tentativa > 0)}"},
            timeout=15.0,
        )
        if resp.status_code != 401:
            break

    resp.raise_for_status()
    return resp.json()

@function_tool
def consultar_faq(dados: ConsultaFAQInput) -> dict:
    resposta = fazer_requisicao("GET", f"/faq/{dados.categoria}")
    resposta.raise_for_status()
    return resposta.json()

def configurar_agente():
    '''
        Foi usado chatgpt modelo 6 para elaborar esse método,
        solicitei dele um método que me permitisse ajustar o
        modo de uso das ferramentas disponíveis ao agente dentro
        de uma variável definida na execução
    '''
    """Seleciona o comportamento do agente para comparar os testes do TP."""
    modo = os.getenv("MODO_AGENTE", "normal").strip().lower()

    if modo == "normal":
        return agente, modo

    configuracoes = {
        # Mesma ferramenta forçada, mas com continuação normal do LLM.
        "classificacao_com_retorno": ("run_llm_again", "classify_user_intent"),
        # Para imediatamente após executar a classificação.
        "classificacao_parada": ("stop_on_first_tool", "classify_user_intent"),
        # Força uma ferramenta específica e depois deixa o LLM responder.
        "faq_obrigatoria": ("run_llm_again", "consultar_faq"),
    }

    if modo not in configuracoes:
        raise ValueError(f"MODO_AGENTE inválido: {modo}")

    comportamento, ferramenta = configuracoes[modo]
    agente_teste = agente.clone(
        name=f"HealthAssist - {modo}",
        tool_use_behavior=comportamento,
        model_settings=ModelSettings(
            tool_choice=ferramenta,
            parallel_tool_calls=False,
        ),
        reset_tool_choice=True,
    )
    return agente_teste, modo

'''Foi usado o ChatGPT modelo 6 para definição das instruções determinadas aqui abaixo.'''
agente = Agent(
    name="HealthAssist",
    model=OpenAIChatCompletionsModel(model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"), openai_client=cliente_gemini,),
    instructions=(
        "Você é o assistente conversacional do HealthAssist. "
        "Para perguntas de saúde, use a ferramenta classify_user_intent "
        "para identificar a intenção do texto enviado. "
        "Informe a intenção e a confiança retornadas pela ferramenta, "
        "sem inventar resultados. "
        "Use o histórico da conversa para compreender referências a mensagens anteriores. "
        "Se o usuário perguntar sobre algo dito antes, responda com base no histórico. "
        "Classificação de intenção não é diagnóstico, orientação de tratamento ou "
        "avaliação de urgência. Não forneça diagnósticos nem prescrições."
    ),
    tools=[classify_user_intent, consultar_faq],
)

def fazer_requisicao(metodo: str, caminho: str, **kwargs) -> httpx.Response:
    for tentativa in range(2):
        resposta = httpx.request(
            metodo,
            f"{API_BASE_URL}{caminho}",
            headers={
                "Authorization": f"Bearer {get_jwt_token(force=tentativa > 0)}"
            },
            timeout=10.0,
            **kwargs,
        )
        if resposta.status_code != 401:
            return resposta

    return resposta


def fazer_login() -> None:
    global API_USERNAME, API_PASSWORD, _token

    API_USERNAME = input("Usuário: ").strip()
    API_PASSWORD = getpass("Senha: ")
    _token = None

    get_jwt_token(force=True)
    print("\nLogin realizado.\n")


def selecionar_conversa() -> dict | None:
    while True:
        print("\n=== Conversas ===")
        print("1 - Criar conversa")
        print("2 - Listar minhas conversas")
        print("3 - Pesquisar conversa pelo nome")
        print("0 - Sair")

        opcao = input("Opção: ").strip()

        if opcao == "0":
            return None

        if opcao == "1":
            nome = input("Nome da conversa: ").strip()
            if not nome:
                print("Informe um nome válido.")
                continue

            resposta = fazer_requisicao(
                "POST", "/conversations", json={"nome": nome}
            )

            if resposta.status_code == 409:
                print("Você já possui uma conversa com esse nome. Use a busca.")
                continue

            resposta.raise_for_status()
            return resposta.json()

        if opcao in ("2", "3"):
            parametros = None

            if opcao == "3":
                busca = input("Buscar por: ").strip()
                if not busca:
                    print("Informe um termo para pesquisar.")
                    continue
                parametros = {"busca": busca}

            resposta = fazer_requisicao(
                "GET", "/conversations", params=parametros
            )
            resposta.raise_for_status()
            conversas = resposta.json()

            if not conversas:
                print("Nenhuma conversa encontrada.")
                continue

            print("\nSuas conversas:")
            for numero, conversa in enumerate(conversas, start=1):
                print(f"{numero} - {conversa['nome']}")

            escolha = input("Número da conversa (Enter para voltar): ").strip()

            if not escolha:
                continue

            if not escolha.isdigit() or not 1 <= int(escolha) <= len(conversas):
                print("Número inválido.")
                continue

            return conversas[int(escolha) - 1]

        print("Opção inválida.")

'''
Como foi usado o chatgpt modelo 6 para elaborar a função de configuração de
uso das ferramentas do modelo eu mandei essa função para ele e solicitei que
incluisse a definição das configurações do modelo usando configurar_agente()
'''
async def conversar(conversa: dict) -> bool:
    """Retorna False para encerrar o programa; True para voltar ao menu."""
    conversa_id = conversa["id"]

    # Validação de propriedade na API antes de abrir o histórico local.
    resposta = fazer_requisicao("GET", f"/conversations/{conversa_id}")
    resposta.raise_for_status()
    conversa_autorizada = resposta.json()

    agente_atual, modo = configurar_agente()
    print(f"Modo do agente: {modo}")

    sessao = SQLiteSession(
        session_id=conversa_autorizada["id"],
        db_path=str(BANCO_CONVERSAS),
    )

    try:
        # Restringe a leitura do banco ao dono do arquivo em sistemas POSIX.
        if os.name == "posix":
            BANCO_CONVERSAS.chmod(0o600)

        historico = await sessao.get_items()
        print(f"\nConversa: {conversa_autorizada['nome']}")
        print(f"Itens recuperados do histórico: {len(historico)}")
        print("Digite 'voltar' para escolher outra conversa ou 'sair' para encerrar.\n")

        while True:
            mensagem = input("Você: ").strip()

            if mensagem.lower() == "voltar":
                return True

            if mensagem.lower() == "sair":
                return False

            if not mensagem:
                continue

            resultado = await Runner.run(
                agente_atual,
                mensagem,
                session=sessao,
            )
            ferramentas = [
                item.tool_name
                for item in resultado.new_items
                if item.type == "tool_call_item"
            ]
            print(f"Ferramentas executadas: {ferramentas or 'nenhuma'}")
            print(f"Chamadas ao modelo: {len(resultado.raw_responses)}")
            print(f"HealthAssist: {resultado.final_output}\n")

    finally:
        sessao.close()


async def main() -> None:
    fazer_login()

    while True:
        conversa = selecionar_conversa()

        if conversa is None:
            break

        continuar = await conversar(conversa)

        if not continuar:
            break

    print("Programa encerrado.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except httpx.HTTPStatusError as erro:
        if erro.response.status_code == 401:
            print("Não autorizado. Confira o login ou as permissões da conversa.")
        elif erro.response.status_code == 404:
            print("Conversa não encontrada ou não pertence à sua conta.")
        else:
            print(f"Erro da API: HTTP {erro.response.status_code}")
    except httpx.RequestError:
        print("Não foi possível conectar à API HealthAssist.")
    except KeyboardInterrupt:
        print("\nPrograma encerrado.")
