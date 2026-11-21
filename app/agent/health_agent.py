import asyncio
import os

import httpx
from agents import Agent, Runner, function_tool
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.environ["API_BASE_URL"]
API_USERNAME = os.environ["API_USERNAME"]
API_PASSWORD = os.environ["API_PASSWORD"]

_token: str | None = None


def get_jwt_token(force: bool = False) -> str:
    global _token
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