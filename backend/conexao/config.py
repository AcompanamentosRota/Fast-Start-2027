"""
config.py — Lê as configurações do arquivo .env.

Por que existe: o resto do código nunca chama os.getenv() direto. Ele pede tudo aqui, e este arquivo
avisa com uma mensagem clara quando falta alguma chave (em vez de um erro estranho lá na frente,
como o 403 com "None/None/None" na URL).
"""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Pasta backend/ (este arquivo está em backend/conexao/config.py)
PASTA_BACKEND = Path(__file__).resolve().parent.parent

# Carrega o backend/.env, rodando o script de qualquer pasta.
# Variáveis que já existem no sistema (ex.: no GitHub Actions) têm prioridade.
load_dotenv(PASTA_BACKEND / ".env")


@dataclass(frozen=True)
class Config:
    """Um 'pacote' com todas as configurações. frozen=True: ninguém altera depois de criado."""
    token_url: str
    tenant_url: str
    client_id: str
    client_secret: str
    space: str
    timeout: int
    max_consultas_paralelas: int


def _obrigatoria(nome: str) -> str:
    valor = (os.getenv(nome) or "").strip()
    if not valor:
        raise SystemExit(f"Falta a chave {nome} no backend/.env (ou ele não foi salvo).")
    return valor


def carregar_config() -> Config:
    return Config(
        token_url=_obrigatoria("DATASPHERE_TOKEN_URL"),
        tenant_url=_obrigatoria("DATASPHERE_TENANT_URL").rstrip("/"),
        client_id=_obrigatoria("DATASPHERE_CLIENT_ID"),
        client_secret=_obrigatoria("DATASPHERE_CLIENT_SECRET"),
        space=os.getenv("DATASPHERE_SPACE") or "DW_BND_COM_SAP",
        timeout=int(os.getenv("ODATA_TIMEOUT") or 300),
        max_consultas_paralelas=int(os.getenv("ODATA_MAX_WORKERS") or 6),
    )
