"""
datasphere.py — Busca no Datasphere a estrutura comercial e o meta x realizado de cada rota, mês a mês.

Três consultas (todas analíticas: o servidor soma o volume agrupando pelas colunas pedidas):

  1. estrutura   AM_BND_BASE_CLIENTE      rota -> consultor, supervisor (SV) e gerência (GC), pelos clientes ativos
  2. metas       AM_FAT_BND_ANALISE_META  rota x agrupador: META_VOLUME do mês (a meta da rota, como no SAC)
  3. realizado   AM_FAT_BND_ANALISE_META  rota x agrupador x status da NF: volume faturado do mês
Só no mês em andamento (como o painel do Q4):
  4. meta_dia    AM_FAT_BND_ANALISE_META  rota da meta x agrupador: META_RECUPERAVEL_ROTA com DATA_MOVIMENTO = hoje
  5. hoje        AM_FAT_BND_ANALISE_META  rota x agrupador (chave da meta): FX_VOL_PADRAO_WF_ONLINE, pedidos de hoje

Regras de volume iguais às do SAC (as mesmas do projeto Incentivo-Q4):
  - mês, rota e agrupador são os da CHAVE DA META (colunas *_Chave_Meta_SAP);
  - realizado = FX_VOL_PADRAO_FAT só com NF_STATUS Acertado, Meta Neg ou Em Aberto;
  - pedido online só entra se estiver 'Inc. e Exp.'.
"""
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date

from conexao.odata import algum, consultar_varias, igual, todos

from . import regras

MODELO_BASE = "AM_BND_BASE_CLIENTE"
MODELO_META = "AM_FAT_BND_ANALISE_META"


class Col:
    """Nomes das colunas no Datasphere."""
    # AM_BND_BASE_CLIENTE
    ROTA = "CD_ROTA"
    GC = "DS_GC_AGRUPADA_ATUAL"
    SV = "DS_SUPERVISOR_ATUAL"
    NOME_SV = "DS_NOME_SUPERVISOR_ATUAL"
    CONSULTOR = "DS_VENDEDOR_ATUAL"
    QTD_CLIENTES = "QUANTIDADE"
    # AM_FAT_BND_ANALISE_META (lado da chave da meta)
    MES = "ANOMES_REF_Chave_Meta_SAP"
    ROTA_META = "CD_ROTA_Chave_Meta_SAP"
    AGRUPADOR = "AGRUPADOR_PRODU_Chave_Meta_SAP"
    META = "META_VOLUME_Chave_Meta_SAP"
    VOLUME = "FX_VOL_PADRAO_FAT"
    STATUS_NF = "NF_STATUS_Nota_Fiscal"
    # só para o mês em andamento
    DATA = "DATA_MOVIMENTO"                        # Edm.Date: filtro sem aspas (DATA_MOVIMENTO eq 2026-12-18)
    META_DIA = "META_RECUPERAVEL_ROTA"             # meta do dia da rota
    HOJE = "FX_VOL_PADRAO_WF_ONLINE"               # volume dos pedidos de hoje
    MES_FAT = "ANOMES_REF"                         # mês e agrupador do faturamento (a meta do dia é lida por eles,
    AGRUPADOR_FAT = "DS_AGRUPADOR_Agrupador_Prod"  # como no Incentivo-Q4), com a rota da meta


FILTRO_CLIENTES_ATIVOS = "FL_CORRENTE eq 'S' and STATUS_CLIENTE eq 'Ativo'"
FILTRO_PEDIDOS_VALIDOS = "(FONTE ne 'WF Online' or SITUACAO_Pedido eq 'Inc. e Exp.')"
STATUS_NF_VALIDOS = {"ACERTADO", "META NEG", "EM ABERTO"}

# Sigla da praça no código do SV ('SV.IT.1') -> gerência agrupada
GC_DA_PRACA = {"IT": "IT_MO", "MO": "IT_MO", "PA": "PA_DI", "DI": "PA_DI", "UR": "UR_RI", "RI": "UR_RI",
               "GU": "GU_PO", "PO": "GU_PO"}
_SV_VALIDO = re.compile(r"^SV\.([A-Z0-9]+)\.(\d+)$")


# ------------------------------------------------------------------ texto
def normalizar(valor) -> str:
    """'Sv. G3. 1' -> 'SV. G3. 1'; tira acentos e espaços sobrando, tudo maiúsculo."""
    texto = unicodedata.normalize("NFKD", str(valor or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.split()).upper()


def codigo_sv(valor) -> str:
    """'Sv. G3. 1' -> 'SV.G3.1'."""
    return normalizar(valor).replace(" ", "")


def gc_do_sv(sv: str) -> str | None:
    """'SV.IT.1' -> 'IT_MO'; 'SV.G1.2' -> 'G1'; balcão (SV.BL.*) ou fora do padrão -> None."""
    m = _SV_VALIDO.match(sv)
    if not m or m.group(1) == "BL":
        return None
    gc = GC_DA_PRACA.get(m.group(1), m.group(1))
    return gc if gc in regras.GC_NOMES else None


def nome_proprio(valor) -> str:
    return " ".join(str(valor or "").split()).title()


def numero(valor) -> float:
    try:
        return float(valor or 0)
    except (TypeError, ValueError):
        return 0.0


# ------------------------------------------------------------------ consultas
def _agrupadores() -> dict[str, str]:
    """agrupador normalizado -> id do pilar (inclui Refrigerantes, que é o gatilho)."""
    mapa = {normalizar(a): pid for pid, p in regras.PILARES.items() for a in p["agrupadores"]}
    mapa.update({normalizar(a): regras.REFRIGERANTES["id"] for a in regras.REFRIGERANTES["agrupadores"]})
    return mapa


def _todos_agrupadores() -> list[str]:
    return [a for p in regras.PILARES.values() for a in p["agrupadores"]] + regras.REFRIGERANTES["agrupadores"]


def tarefas_do_mes(anomes: str) -> dict[str, tuple]:
    base = todos(igual(Col.MES, anomes), algum(Col.AGRUPADOR, _todos_agrupadores()))
    return {
        f"metas_{anomes}": (MODELO_META, [Col.ROTA_META, Col.AGRUPADOR, Col.META], base),
        f"real_{anomes}": (MODELO_META, [Col.ROTA_META, Col.AGRUPADOR, Col.STATUS_NF, Col.VOLUME],
                           todos(base, FILTRO_PEDIDOS_VALIDOS)),
    }


def tarefas_de_hoje(hoje: date) -> dict[str, tuple]:
    """Meta do dia e pedidos de hoje (só fazem sentido no mês em andamento)."""
    anomes, ags = hoje.strftime("%Y%m"), _todos_agrupadores()
    return {
        "meta_dia": (MODELO_META, [Col.ROTA_META, Col.AGRUPADOR_FAT, Col.META_DIA],
                     todos(igual(Col.MES_FAT, anomes), algum(Col.AGRUPADOR_FAT, ags), f"{Col.DATA} eq {hoje.isoformat()}")),
        "hoje": (MODELO_META, [Col.ROTA_META, Col.AGRUPADOR, Col.HOJE],
                 todos(igual(Col.MES, anomes), algum(Col.AGRUPADOR, ags), FILTRO_PEDIDOS_VALIDOS)),
    }


def buscar(meses: list[str], hoje: date | None = None) -> dict:
    """Roda todas as consultas em paralelo e devolve {"estrutura": [...], "volumes": {mes: {rota: {pilar: {...}}}}}.

    Se `hoje` cair num dos meses, esse mês ganha também "meta_dia" e "hoje" em cada rota x pilar.
    """
    tarefas = {"estrutura": (MODELO_BASE, [Col.ROTA, Col.GC, Col.SV, Col.NOME_SV, Col.CONSULTOR, Col.QTD_CLIENTES],
                             FILTRO_CLIENTES_ATIVOS)}
    for mes in meses:
        tarefas.update(tarefas_do_mes(mes))
    em_andamento = hoje.strftime("%Y%m") if hoje and hoje.strftime("%Y%m") in meses else None
    if em_andamento:
        tarefas.update(tarefas_de_hoje(hoje))
    linhas = consultar_varias(tarefas)
    volumes = {mes: montar_volumes(linhas[f"metas_{mes}"], linhas[f"real_{mes}"]) for mes in meses}
    if em_andamento:
        somar_do_dia(volumes[em_andamento], linhas["meta_dia"], Col.AGRUPADOR_FAT, Col.META_DIA, "meta_dia")
        somar_do_dia(volumes[em_andamento], linhas["hoje"], Col.AGRUPADOR, Col.HOJE, "hoje")
    return {"estrutura": montar_estrutura(linhas["estrutura"]), "volumes": volumes, "mes_do_dia": em_andamento}


# ------------------------------------------------------------------ montagem
def montar_estrutura(linhas: list[dict]) -> list[dict]:
    """Uma entrada por rota: [{rota, consultor, sv, nome_sv, gc}].

    A base vem por cliente (somada). Se uma rota aparece com mais de um SV/consultor, fica o que tem mais clientes.
    Ficam de fora: rotas eventuais (EV*), SV de balcão (SV.BL.*) e SV fora do padrão.
    """
    votos: dict[str, Counter] = defaultdict(Counter)
    for l in linhas:
        rota = str(l.get(Col.ROTA) or "").strip().upper()
        sv = codigo_sv(l.get(Col.SV))
        gc = gc_do_sv(sv)
        if not rota or rota.startswith("EV") or not gc:
            continue
        chave = (sv, nome_proprio(l.get(Col.NOME_SV)), gc, nome_proprio(l.get(Col.CONSULTOR)))
        votos[rota][chave] += int(numero(l.get(Col.QTD_CLIENTES)) or 1)
    estrutura = []
    for rota, contagem in sorted(votos.items()):
        (sv, nome_sv, gc, consultor), _ = contagem.most_common(1)[0]
        estrutura.append({"rota": rota, "consultor": consultor, "sv": sv, "nome_sv": nome_sv, "gc": gc})
    return estrutura


def montar_volumes(linhas_meta: list[dict], linhas_real: list[dict]) -> dict:
    """{rota: {pilar: {"meta": x, "realizado": y}}} de um mês."""
    mapa = _agrupadores()
    volumes: dict = defaultdict(lambda: defaultdict(lambda: {"meta": 0.0, "realizado": 0.0}))

    # Meta: as linhas podem repetir por rota x agrupador; vale o MAIOR valor (como no SAC)
    maior: dict = {}
    for l in linhas_meta:
        rota, pilar = str(l.get(Col.ROTA_META) or "").upper(), mapa.get(normalizar(l.get(Col.AGRUPADOR)))
        if rota and pilar:
            maior[(rota, pilar)] = max(maior.get((rota, pilar), 0.0), numero(l.get(Col.META)))
    for (rota, pilar), meta in maior.items():
        volumes[rota][pilar]["meta"] = meta

    # Realizado: soma só os status de NF válidos
    for l in linhas_real:
        rota, pilar = str(l.get(Col.ROTA_META) or "").upper(), mapa.get(normalizar(l.get(Col.AGRUPADOR)))
        if rota and pilar and normalizar(l.get(Col.STATUS_NF)) in STATUS_NF_VALIDOS:
            volumes[rota][pilar]["realizado"] += numero(l.get(Col.VOLUME))

    return {r: {p: dict(v) for p, v in ps.items()} for r, ps in volumes.items()}


def somar_do_dia(volumes_mes: dict, linhas: list[dict], col_agrupador: str, col_valor: str, campo: str) -> None:
    """Soma a medida do dia (meta do dia ou pedidos de hoje) em volumes_mes[rota][pilar][campo]."""
    mapa = _agrupadores()
    for l in linhas:
        rota, pilar = str(l.get(Col.ROTA_META) or "").upper(), mapa.get(normalizar(l.get(col_agrupador)))
        if rota and pilar:
            v = volumes_mes.setdefault(rota, {}).setdefault(pilar, {"meta": 0.0, "realizado": 0.0})
            v[campo] = v.get(campo, 0.0) + numero(l.get(col_valor))
