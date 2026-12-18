"""
autenticacao.py — Pede o token de acesso ao SAP (o mesmo que você fez no scripts/testar_token.py).

Novidade em relação ao teste: o token fica guardado na memória ("cache") e só pedimos outro quando
ele está perto de vencer. Assim, 50 consultas usam o mesmo token, em vez de pedir 50 tokens.
"""
import threading
import time

import requests

from .config import carregar_config

_token = None          # o token atual
_vence_em = 0.0        # momento (em segundos) em que ele vence
_trava = threading.Lock()   # evita que duas consultas em paralelo peçam token ao mesmo tempo


def obter_token(forcar_novo: bool = False) -> str:
    global _token, _vence_em
    with _trava:
        # Reaproveita o token se ainda faltar mais de 1 minuto para vencer
        if _token and not forcar_novo and time.time() < _vence_em - 60:
            return _token

        cfg = carregar_config()
        resposta = requests.post(
            cfg.token_url,
            data={"grant_type": "client_credentials"},
            auth=(cfg.client_id, cfg.client_secret),
            timeout=60,
        )
        if resposta.status_code != 200:
            raise SystemExit(f"Token recusado (HTTP {resposta.status_code}). Confira o .env.\n{resposta.text[:300]}")
        try:
            dados = resposta.json()
        except ValueError:
            # Foi o que aconteceu com as URLs trocadas: 200, mas uma página HTML em vez de JSON
            raise SystemExit("A resposta do token não é JSON: confira se TOKEN_URL e TENANT_URL não estão trocadas.")

        _token = dados["access_token"]
        _vence_em = time.time() + int(dados.get("expires_in", 3600))
        return _token
