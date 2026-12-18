"""
odata.py — Faz as consultas aos modelos do Datasphere (a versão "de produção" do scripts/primeira_consulta.py).

Como uma consulta funciona:
    URL     {tenant}/api/v1/datasphere/consumption/analytical/{space}/{modelo}/{modelo}
    $select colunas que você quer. Em modelo ANALÍTICO, o servidor SOMA as medidas (volume, meta)
            agrupando pelas colunas de texto escolhidas. Ex.: $select=ROTA,AGRUPADOR,VOLUME devolve
            uma linha por rota x agrupador, com o volume já somado.
    $filter condições, ex.: ANOMES_REF eq '202701' and (AGRUPADOR eq 'Sucos' or AGRUPADOR eq 'Powerade')

O que este arquivo resolve para você:
    - coloca o token no cabeçalho;
    - tenta de novo quando o servidor está ocupado (429/502/503/504) ou a rede cai;
    - segue a paginação: o Datasphere entrega blocos de linhas e manda um "@odata.nextLink"
      apontando para o próximo bloco; seguimos até acabar.
"""
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urljoin

import requests

from .config import carregar_config
from .autenticacao import obter_token

TENTATIVAS = 4
STATUS_TEMPORARIOS = {429, 500, 502, 503, 504}
DICAS = {
    400: "Consulta recusada: confira nomes de colunas e o $filter.",
    401: "Token recusado: confira as credenciais no .env.",
    403: "Sem permissão para este space/modelo (ou o endereço está errado).",
    404: "Modelo não encontrado: confira o nome (maiúsculas importam).",
}


class ErroConsulta(Exception):
    pass


def url_do_modelo(modelo: str) -> str:
    cfg = carregar_config()
    return f"{cfg.tenant_url}/api/v1/datasphere/consumption/analytical/{cfg.space}/{modelo}/{modelo}"


def _montar_url(url: str, parametros: dict) -> str:
    # Mantém $ , ( ) ' legíveis na URL (o Datasphere aceita e fica mais fácil de depurar)
    partes = [f"{k}={quote(str(v), safe=chr(36) + ',()/:' + chr(39))}" for k, v in parametros.items() if v]
    return url + "?" + "&".join(partes) if partes else url


def _get(url: str) -> dict:
    cfg = carregar_config()
    for tentativa in range(1, TENTATIVAS + 1):
        cabecalho = {"Authorization": f"Bearer {obter_token()}", "Accept": "application/json"}
        try:
            r = requests.get(url, headers=cabecalho, timeout=cfg.timeout)
        except requests.ConnectionError:
            if tentativa == TENTATIVAS:
                raise
            time.sleep(2 ** tentativa)
            continue
        if r.status_code == 401 and tentativa == 1:
            obter_token(forcar_novo=True)       # token venceu no meio do caminho: pede outro
            continue
        if r.status_code in STATUS_TEMPORARIOS and tentativa < TENTATIVAS:
            time.sleep(2 ** tentativa)          # espera 2, 4, 8 segundos
            continue
        if r.status_code != 200:
            dica = DICAS.get(r.status_code, "veja a resposta abaixo")
            raise ErroConsulta(f"HTTP {r.status_code} ({dica})\nURL: {url[:300]}\nResposta: {r.text[:500]}")
        return r.json()
    raise ErroConsulta(f"Sem resposta após {TENTATIVAS} tentativas: {url[:300]}")


def consultar(modelo: str, colunas: list[str], filtro: str | None = None, top: int | None = None) -> list[dict]:
    """Todas as linhas da consulta (todas as páginas), como lista de dicionários."""
    url = _montar_url(url_do_modelo(modelo), {"$select": ",".join(colunas), "$filter": filtro, "$top": top})
    linhas: list[dict] = []
    while url:
        corpo = _get(url)
        linhas.extend({k: v for k, v in item.items() if not k.startswith("@")} for item in corpo.get("value", []))
        if top and len(linhas) >= top:
            return linhas[:top]
        proximo = corpo.get("@odata.nextLink")
        url = urljoin(corpo.get("@odata.context") or url, proximo) if proximo else None
    return linhas


def consultar_varias(tarefas: dict[str, tuple]) -> dict[str, list[dict]]:
    """Roda várias consultas ao mesmo tempo. tarefas = {nome: (modelo, colunas, filtro)} -> {nome: linhas}."""
    cfg = carregar_config()
    with ThreadPoolExecutor(max_workers=max(1, min(cfg.max_consultas_paralelas, len(tarefas)))) as ex:
        futuros = {nome: ex.submit(consultar, *args) for nome, args in tarefas.items()}
        return {nome: f.result() for nome, f in futuros.items()}


# ---- Ajudantes para montar o $filter -------------------------------------------------------------
def igual(coluna: str, valor) -> str:
    """igual('ANOMES_REF', '202701') -> "ANOMES_REF eq '202701'" (aspas simples escapadas)."""
    return f"{coluna} eq '{str(valor).replace(chr(39), chr(39) * 2)}'"


def algum(coluna: str, valores: list) -> str:
    """algum('AG', ['Sucos', 'Powerade']) -> "(AG eq 'Sucos' or AG eq 'Powerade')"."""
    return "(" + " or ".join(igual(coluna, v) for v in valores) + ")"


def todos(*condicoes: str | None) -> str:
    """Junta condições com 'and', ignorando as vazias."""
    return " and ".join(c for c in condicoes if c)
