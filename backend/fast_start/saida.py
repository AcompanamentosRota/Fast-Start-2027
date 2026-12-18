"""
saida.py — Lê os ajustes manuais (pasta config/) e grava a API (pasta api/v1/).

Ajustes manuais (editados por pessoas, sem mexer no código):
  config/canais.json      canal de cada rota e, se precisar, de um SV   {"rotas": {"111": "Mista"}, "supervisores": {"SV.AN.1": "Segmentada"}}
  config/missoes.json     % de Missões Guiadas por rota e mês           {"202701": {"111": 100.0}}
  config/confrontos.json  confrontos do mês                             [{"mes": "202701", "desafiante": "SV.G1.1", "desafiado": "SV.PA.4", "pilar": "sucos"}]
  config/pilares.json     troca de pilares de um cargo num mês          {"202702": {"consultor_mista": ["sabores", ...]}}
"""
import json
from datetime import datetime
from pathlib import Path

from . import regras

PASTA_PROJETO = Path(__file__).resolve().parents[2]
PASTA_CONFIG = PASTA_PROJETO / "config"
PASTA_API = PASTA_PROJETO / "api"
VERSAO = "v1"


def _ler(nome: str, padrao):
    arquivo = PASTA_CONFIG / nome
    if not arquivo.exists():
        return padrao
    return json.loads(arquivo.read_text(encoding="utf-8"))


def ler_ajustes() -> dict:
    return {
        "canais": _ler("canais.json", {"rotas": {}, "supervisores": {}}),
        "missoes": _ler("missoes.json", {}),
        "confrontos": _ler("confrontos.json", []),
        "pilares": _ler("pilares.json", {}),
    }


def _limpar(p: dict) -> dict:
    """Participante para a API (sem campos internos)."""
    out = {k: v for k, v in p.items() if k not in ("rotas", "nivel")}
    if p["nivel"] == "sv":
        out["rotas"] = p["rotas"]
    return out


def montar_arquivos(resultado: dict, situacao_mes: dict, agora: datetime, avisos: list[str]) -> dict[str, object]:
    """{caminho relativo: conteúdo} de todos os JSONs da API."""
    parts = resultado["participantes"]
    por_nivel = lambda n: [_limpar(p) for p in parts if p["nivel"] == n]  # noqa: E731
    gerentes = por_nivel("gc")
    for g in gerentes:
        g["supervisores"] = [p["id"] for p in parts if p["nivel"] == "sv" and p["gc"] == g["id"]]
    carimbo = agora.isoformat(timespec="seconds")
    cab = {"atualizado_em": carimbo}

    nomes = {p["id"]: p["nome"] for p in parts}
    ranking = {}
    for cargo, r in resultado["ranking"].items():
        com_nome = lambda ls: [{**l, "nome": nomes[l["id"]]} for l in ls]  # noqa: E731
        ranking[cargo] = com_nome(r) if isinstance(r, list) else {m: com_nome(ls) for m, ls in r.items()}

    index = {
        **cab,
        "incentivo": "Fast Start 2027",
        "periodo": {"inicio": regras.MESES_DO_INCENTIVO[0], "fim": regras.MESES_DO_INCENTIVO[-1]},
        "meses": [{"anomes": m, "rotulo": regras.rotulo_mes(m), "situacao": s} for m, s in situacao_mes.items()],
        "pilares": [{"id": k, "nome": v["nome"]} for k, v in regras.PILARES.items()],
        "cargos": [{"id": k, "nome": v, "pilares": regras.PILARES_POR_CARGO[k]} for k, v in regras.CARGOS.items()],
        "trocas_de_pilar": {"gc": regras.GC_TROCA_PILAR, "por_mes": ler_ajustes()["pilares"]},
        "faixas": [{"a_partir_de_pct": m, "pontos": p} for m, p in regras.FAIXAS] + [{"a_partir_de_pct": 0, "pontos": 0}],
        "gatilhos": {"volume_refrigerantes_pct": regras.GATILHO_VOLUME_PCT, "pontos": regras.GATILHO_PONTOS,
                     "pontos_acompanhante_gc": regras.PONTOS_ACOMPANHANTE_GC},
        "pontos_confronto": regras.PONTOS_CONFRONTO,
        "premios": {c: {str(k): v for k, v in d.items()} for c, d in regras.PREMIOS.items()},
        "gerencias": [{"id": k, "nome": v} for k, v in regras.GC_NOMES.items()],
        "produtos_volume": [{"id": k, "nome": regras.REFRIGERANTES["nome"] if k == "refrigerantes"
                             else regras.PILARES[k]["nome"]} for k in regras.PRODUTOS_VOLUME],
        "arquivos": {"volumes": "volumes.json", "gerentes": "gerentes.json", "supervisores": "supervisores.json",
                     "consultores": "consultores.json", "ranking": "ranking.json", "confrontos": "confrontos.json"},
        "avisos": avisos,
    }
    return {
        "index.json": index,
        "gerentes.json": {**cab, "itens": gerentes},
        "supervisores.json": {**cab, "itens": por_nivel("sv")},
        "consultores.json": {**cab, "itens": por_nivel("consultor")},
        "ranking.json": {**cab, **ranking},
        "confrontos.json": {**cab, "itens": resultado["confrontos"]},
        "volumes.json": {**cab, **resultado["volumes"]},
    }


def gravar(arquivos: dict, pasta: Path) -> Path:
    destino = Path(pasta) / VERSAO
    destino.mkdir(parents=True, exist_ok=True)
    for nome, conteudo in arquivos.items():
        (destino / nome).write_text(json.dumps(conteudo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return destino
