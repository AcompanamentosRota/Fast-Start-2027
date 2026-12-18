"""
calculo.py — O motor do Fast Start: % por pilar, pontos, confrontos, gatilhos e ranking.

Não acessa a rede: recebe a estrutura (rota -> SV -> GC), os volumes por mês e os ajustes manuais
(canais, missões, confrontos, pilares do mês) e devolve tudo calculado. Por isso dá para testar com
dados inventados (tests/test_calculo.py).

Ordem das contas:
  1. soma meta e realizado de cada consultor (rota), supervisor e gerente, por pilar e por mês;
  2. % = realizado / meta e pontos pela faixa (regras.FAIXAS);
  3. confrontos: quem tiver o maior % no pilar do desafio leva +5 no mês (só com o mês fechado);
  4. gatilhos: pontos mínimos e % de Refrigerantes ≥ 95;
  5. ranking: pontos (maior primeiro), desempate pelo % de Refrigerantes.

Sobre o %: a regra manda calcular SEM arredondar (a tela é que trunca em 1 casa). Por isso as somas e a divisão
são feitas em Decimal (aritmética decimal exata), e não direto em float: em float, meta 9,0 e realizado 8,1 dariam
89,99999…% e o 90% exato perderia a faixa. Os volumes chegam com poucas casas, então a conta em Decimal é exata e
o % só vira float no final, para ir ao JSON (precisão de ~15 dígitos, sem arredondamento de regra).
"""
from collections import Counter
from decimal import Decimal

from . import regras

MISTA, SEGMENTADA = "Mista", "Segmentada"
CANAIS = (MISTA, SEGMENTADA)


def r1(x):
    return None if x is None else round(x, 1)


def dec(x) -> Decimal:
    """Número -> Decimal com o mesmo valor que aparece no dado (repr do float), sem o ruído binário."""
    return x if isinstance(x, Decimal) else Decimal(repr(float(x)))


def percentual(meta, realizado) -> float | None:
    """realizado ÷ meta × 100, exato (sem arredondar). None quando não há meta."""
    if not meta or realizado is None:
        return None
    return float(dec(realizado) * 100 / dec(meta))


def bloco(meta, realizado) -> dict:
    """{"meta", "realizado", "pct"}; pct = None quando não há meta (não dá para medir).
    Meta e realizado saem com 1 casa (só exibição); o pct é calculado com os valores exatos."""
    return {"meta": r1(None if meta is None else float(meta)), "realizado": r1(None if realizado is None else float(realizado)),
            "pct": percentual(meta, realizado)}


def somar_exato(volumes_mes: dict, rotas: list[str], pilar: str, campo: str) -> Decimal:
    return sum((dec(volumes_mes.get(r, {}).get(pilar, {}).get(campo, 0.0)) for r in rotas), Decimal(0))


def somar(volumes_mes: dict, rotas: list[str], pilar: str) -> dict:
    return bloco(somar_exato(volumes_mes, rotas, pilar, "meta"), somar_exato(volumes_mes, rotas, pilar, "realizado"))


def cargo_por_canal(nivel: str, canal: str | None) -> str | None:
    if canal not in CANAIS:
        return None
    return f"{nivel}_{'mista' if canal == MISTA else 'segmentada'}"


def pilares_do_cargo(cargo: str, mes: str, ajustes: dict, gc: str | None = None) -> list[str]:
    """Pilares do cargo no mês: o padrão, a troca do mês (config/pilares.json) e a troca do GC AT."""
    lista = list(ajustes.get("pilares", {}).get(mes, {}).get(cargo) or regras.PILARES_POR_CARGO[cargo])
    if cargo == "gc" and gc in regras.GC_TROCA_PILAR:
        lista = [regras.GC_TROCA_PILAR[gc].get(p, p) for p in lista]
    return lista


def canal_do_sv(sv: str, canais_rotas: list[str | None], ajuste: str | None) -> tuple[str | None, str | None]:
    """(canal, aviso). Ajuste manual primeiro; senão, o canal da maioria das rotas da mesa; empate = sem canal."""
    if ajuste in CANAIS:
        return ajuste, None
    contagem = Counter(c for c in canais_rotas if c in CANAIS)
    if not contagem:
        return None, f"{sv}: nenhuma rota com canal; fora do ranking (informe em config/canais.json -> supervisores)"
    (primeiro, n1), *resto = contagem.most_common()
    if resto and resto[0][1] == n1:
        return None, f"{sv}: empate de rotas Mista e Segmentada; fora do ranking até escolher em config/canais.json"
    return primeiro, None


# ------------------------------------------------------------------ participantes
def montar_participantes(estrutura: list[dict], ajustes: dict) -> tuple[list[dict], list[str]]:
    """Lista de participantes: um por consultor (rota), supervisor e gerente, com as rotas que somam em cada um."""
    avisos: list[str] = []
    canais = ajustes.get("canais", {})
    canal_rota = {e["rota"]: canais.get("rotas", {}).get(e["rota"]) for e in estrutura}
    pessoas: list[dict] = []

    for e in estrutura:
        canal = canal_rota[e["rota"]] if canal_rota[e["rota"]] in CANAIS else None
        pessoas.append({"id": e["rota"], "nivel": "consultor", "nome": e["consultor"], "canal": canal,
                        "cargo": cargo_por_canal("consultor", canal), "sv": e["sv"], "gc": e["gc"],
                        "rotas": [e["rota"]]})
    sem_canal = [e["rota"] for e in estrutura if canal_rota[e["rota"]] not in CANAIS]
    if sem_canal:
        avisos.append("Rotas sem canal (fora dos pontos e do ranking de consultor, mas somam no SV e no GC): "
                      + ", ".join(sem_canal))

    svs: dict[str, dict] = {}
    for e in estrutura:
        svs.setdefault(e["sv"], {"nome": e["nome_sv"], "gc": e["gc"], "rotas": []})["rotas"].append(e["rota"])
    for sv, d in sorted(svs.items()):
        canal, aviso = canal_do_sv(sv, [canal_rota[r] for r in d["rotas"]], canais.get("supervisores", {}).get(sv))
        if aviso:
            avisos.append(aviso)
        pessoas.append({"id": sv, "nivel": "sv", "nome": d["nome"], "canal": canal,
                        "cargo": cargo_por_canal("sv", canal), "sv": sv, "gc": d["gc"], "rotas": d["rotas"]})

    gcs: dict[str, list[str]] = {}
    for e in estrutura:
        gcs.setdefault(e["gc"], []).append(e["rota"])
    for gc in regras.GC_NOMES:
        if gc in gcs:
            pessoas.append({"id": gc, "nivel": "gc", "nome": regras.GC_NOMES[gc], "canal": None, "cargo": "gc",
                            "sv": None, "gc": gc, "rotas": gcs[gc]})
    return pessoas, avisos


# ------------------------------------------------------------------ meses
def calcular_mes(p: dict, mes: str, volumes_mes: dict, ajustes: dict) -> dict:
    """Pilares, pontos e Refrigerantes de um participante num mês."""
    out = {"pilares": {}, "refrigerantes": somar(volumes_mes, p["rotas"], regras.REFRIGERANTES["id"])}
    if not p["cargo"]:
        # sem canal: mostra só o volume dos pilares de volume, sem pontos
        for pid in [k for k in regras.PILARES if k != "missoes"]:
            out["pilares"][pid] = {**somar(volumes_mes, p["rotas"], pid), "pontos": None, "situacao": "sem_canal"}
        out.update(pontos_pilares=None, pontos_confrontos=None, pontos=None)
        return out

    for pid in pilares_do_cargo(p["cargo"], mes, ajustes, p["gc"]):
        if pid == "missoes":
            pct = ajustes.get("missoes", {}).get(mes, {}).get(p["id"])
            b = {"meta": None, "realizado": None, "pct": None if pct is None else float(pct)}
            situacao = "ok" if pct is not None else "sem_dados"
        else:
            b = somar(volumes_mes, p["rotas"], pid)
            situacao = "ok" if b["pct"] is not None else "sem_meta"
        out["pilares"][pid] = {**b, "pontos": regras.pontos_da_faixa(b["pct"]), "situacao": situacao}
    out["pontos_pilares"] = sum(x["pontos"] for x in out["pilares"].values())
    out["pontos_confrontos"] = 0
    out["pontos"] = out["pontos_pilares"]
    return out


# ------------------------------------------------------------------ confrontos
def resolver_confrontos(pessoas: dict[str, dict], ajustes: dict, situacao_mes: dict[str, str],
                        volumes: dict) -> tuple[list, list]:
    """Valida cada confronto, decide o vencedor e soma +5 no mês do vencedor (só com o mês fechado)."""
    resultados, avisos = [], []
    for i, c in enumerate(ajustes.get("confrontos", []), 1):
        mes, pilar = str(c.get("mes", "")), c.get("pilar")
        a = pessoas.get(c.get("desafiante"))
        b = pessoas.get(c.get("desafiado"))
        problema = None
        if mes not in situacao_mes:
            problema = f"mês {mes} fora do período calculado"
        elif not a or not b or a["nivel"] not in ("gc", "sv") or a["nivel"] != b["nivel"]:
            problema = "desafiante e desafiado precisam ser dois GCs ou dois SVs existentes"
        elif a["id"] == b["id"]:
            problema = "desafiante e desafiado são o mesmo"
        elif a["nivel"] == "sv" and (not a["canal"] or a["canal"] != b["canal"]):
            problema = "SVs de canais diferentes (Mista só desafia Mista; Segmentada só Segmentada)"
        elif pilar not in pilares_do_cargo(a["cargo"], mes, ajustes, a["gc"]) or pilar == "missoes":
            problema = f"pilar '{pilar}' não é pilar de volume do cargo do desafiante"
        if problema:
            avisos.append(f"Confronto {i} ignorado: {problema}")
            resultados.append({**c, "situacao": "invalido", "motivo": problema})
            continue

        pa = a["meses"][mes]["pilares"].get(pilar, {}).get("pct")
        pb = b["meses"][mes]["pilares"].get(pilar, {}).get("pct")
        # Desempate (% do pilar exatamente igual): maior VOLUME realizado de Refrigerantes no mês do confronto
        # (volume absoluto, exato; não é o %)
        rid = regras.REFRIGERANTES["id"]
        ra = somar_exato(volumes.get(mes, {}), a["rotas"], rid, "realizado")
        rb = somar_exato(volumes.get(mes, {}), b["rotas"], rid, "realizado")
        criterio = "pilar"
        if pa is None or pb is None:
            vencedor, situacao = None, "sem_dados"
        elif pa != pb:
            vencedor = a["id"] if pa > pb else b["id"]
        elif ra != rb:
            vencedor, criterio = (a["id"] if ra > rb else b["id"]), "refrigerantes"
        else:
            vencedor, situacao = None, "empate"
        if vencedor:
            situacao = "encerrado" if situacao_mes[mes] == "fechado" else "em_andamento"
        if vencedor and situacao == "encerrado":
            pessoas[vencedor]["meses"][mes]["pontos_confrontos"] += regras.PONTOS_CONFRONTO
        resultados.append({"mes": mes, "nivel": a["nivel"], "pilar": pilar,
                           "desafiante": {"id": a["id"], "nome": a["nome"], "pct": pa, "refrigerantes_realizado": float(ra)},
                           "desafiado": {"id": b["id"], "nome": b["nome"], "pct": pb, "refrigerantes_realizado": float(rb)},
                           "criterio": criterio if vencedor else None,
                           "vencedor": vencedor if situacao == "encerrado" else None,
                           "liderando": vencedor if situacao == "em_andamento" else None,
                           "pontos": regras.PONTOS_CONFRONTO if situacao == "encerrado" else 0,
                           "situacao": situacao})
    return resultados, avisos


# ------------------------------------------------------------------ gatilhos e ranking
def bate_volume(refri: dict) -> bool:
    return refri["pct"] is not None and refri["pct"] >= regras.GATILHO_VOLUME_PCT


def ordenar(itens: list[dict], pontos, refri_pct) -> list[dict]:
    """Pontos (maior primeiro); desempate pelo maior % de Refrigerantes; depois pelo id (estável)."""
    return sorted(itens, key=lambda p: (-(pontos(p) or 0), -(refri_pct(p) if refri_pct(p) is not None else -1e9), p["id"]))


def numerar(ordenados: list[dict], cargo: str, elegivel) -> list[dict]:
    """Posição para todos; posição oficial e prêmio só para quem bateu os gatilhos."""
    linhas, oficial = [], 0
    for pos, p in enumerate(ordenados, 1):
        ok = elegivel(p)
        oficial += 1 if ok else 0
        linhas.append({"posicao": pos, "posicao_oficial": oficial if ok else None,
                       "premio": regras.PREMIOS.get(cargo, {}).get(oficial) if ok else None, "id": p["id"]})
    return linhas


# ------------------------------------------------------------------ conferência de volumes (sem regra de incentivo)
def volumes_por_nivel(estrutura: list[dict], volumes: dict, meses: list[str], mes_do_dia: str | None = None) -> dict:
    """Meta x realizado dos 7 produtos (regras.PRODUTOS_VOLUME) na empresa, em cada GC, SV e rota, mês a mês.

    Mesmos produtos para todos (sem pilar por cargo, sem canal, sem pontos): é a base para conferir com o SAC.
    No mês em andamento (mes_do_dia), cada produto traz também "meta_dia" e "hoje", e o pct passa a ser
    (realizado + hoje) / meta.
    """
    def produto(m: str, rotas: list[str], k: str) -> dict:
        b = somar(volumes.get(m, {}), rotas, k)
        if m == mes_do_dia:   # mês em andamento: meta do dia e pedidos de hoje
            for campo in ("meta_dia", "hoje"):
                b[campo] = r1(sum(volumes[m].get(r, {}).get(k, {}).get(campo, 0.0) for r in rotas))
            # % do mês em andamento = (realizado + pedidos de hoje) / meta do mês, como no painel do Q4
            b["pct"] = percentual(somar_exato(volumes[m], rotas, k, "meta"),
                                  somar_exato(volumes[m], rotas, k, "realizado") + somar_exato(volumes[m], rotas, k, "hoje"))
        return b

    def meses_de(rotas: list[str]) -> dict:
        return {m: {k: produto(m, rotas, k) for k in regras.PRODUTOS_VOLUME} for m in meses}

    todas = [e["rota"] for e in estrutura]
    gcs: dict[str, list[str]] = {}
    svs: dict[str, dict] = {}
    for e in estrutura:
        gcs.setdefault(e["gc"], []).append(e["rota"])
        svs.setdefault(e["sv"], {"nome": e["nome_sv"], "gc": e["gc"], "rotas": []})["rotas"].append(e["rota"])
    return {
        "empresa": {"id": "EMPRESA", "nome": "Total empresa", "meses": meses_de(todas)},
        "gerencias": [{"id": g, "nome": regras.GC_NOMES[g], "meses": meses_de(gcs[g])}
                      for g in regras.GC_NOMES if g in gcs],
        "supervisores": [{"id": sv, "nome": d["nome"], "gc": d["gc"], "meses": meses_de(d["rotas"])}
                         for sv, d in sorted(svs.items())],
        "rotas": [{"id": e["rota"], "nome": e["consultor"], "sv": e["sv"], "gc": e["gc"], "meses": meses_de([e["rota"]])}
                  for e in estrutura],
    }


def calcular(estrutura: list[dict], volumes: dict, ajustes: dict, situacao_mes: dict[str, str],
             mes_do_dia: str | None = None) -> dict:
    """Tudo calculado. situacao_mes = {"202701": "fechado", "202702": "parcial", ...}."""
    lista, avisos = montar_participantes(estrutura, ajustes)
    meses = list(situacao_mes)
    for p in lista:
        p["meses"] = {m: calcular_mes(p, m, volumes.get(m, {}), ajustes) for m in meses}
    pessoas = {p["id"]: p for p in lista}
    confrontos, av = resolver_confrontos(pessoas, ajustes, situacao_mes, volumes)
    avisos += av

    for p in lista:
        for m in meses:
            x = p["meses"][m]
            if x["pontos"] is not None:
                x["pontos"] = x["pontos_pilares"] + x["pontos_confrontos"]
            if p["nivel"] == "consultor" and p["cargo"]:
                x["gatilho_pontos"] = x["pontos"] >= regras.GATILHO_PONTOS[p["cargo"]]
                x["gatilho_volume"] = bate_volume(x["refrigerantes"])
                x["elegivel"] = x["gatilho_pontos"] and x["gatilho_volume"]
        if p["nivel"] in ("gc", "sv"):
            # acumulado com os volumes exatos de cada mês (não a soma dos valores já com 1 casa)
            rid = regras.REFRIGERANTES["id"]
            refri = bloco(sum((somar_exato(volumes.get(m, {}), p["rotas"], rid, "meta") for m in meses), Decimal(0)),
                          sum((somar_exato(volumes.get(m, {}), p["rotas"], rid, "realizado") for m in meses), Decimal(0)))
            pts = None if not p["cargo"] else sum(p["meses"][m]["pontos"] for m in meses)
            acum = {"pontos": pts, "refrigerantes": refri}
            if p["cargo"]:
                acum["gatilho_pontos"] = pts >= regras.GATILHO_PONTOS[p["cargo"]]
                acum["gatilho_volume"] = bate_volume(refri)
                acum["elegivel"] = acum["gatilho_pontos"] and acum["gatilho_volume"]
                if p["cargo"] == "gc":
                    acum["acompanhante"] = pts >= regras.PONTOS_ACOMPANHANTE_GC and acum["elegivel"]
            p["acumulado"] = acum

    # Ranking: GC e SV pelo acumulado do período; consultor a cada mês
    ranking: dict = {}
    for cargo in ("gc", "sv_mista", "sv_segmentada"):
        grupo = [p for p in lista if p["cargo"] == cargo]
        ordem = ordenar(grupo, lambda p: p["acumulado"]["pontos"], lambda p: p["acumulado"]["refrigerantes"]["pct"])
        ranking[cargo] = numerar(ordem, cargo, lambda p: p["acumulado"]["elegivel"])
    for cargo in ("consultor_mista", "consultor_segmentada"):
        grupo = [p for p in lista if p["cargo"] == cargo]
        ranking[cargo] = {}
        for m in meses:
            ordem = ordenar(grupo, lambda p: p["meses"][m]["pontos"], lambda p: p["meses"][m]["refrigerantes"]["pct"])
            ranking[cargo][m] = numerar(ordem, cargo, lambda p: p["meses"][m]["elegivel"])

    # Devolve a posição para dentro de cada participante (facilita a vida da tela)
    for cargo, r in ranking.items():
        if isinstance(r, list):
            for linha in r:
                pessoas[linha["id"]]["ranking"] = {k: linha[k] for k in ("posicao", "posicao_oficial", "premio")}
        else:
            for m, linhas in r.items():
                for linha in linhas:
                    pessoas[linha["id"]]["meses"][m]["ranking"] = {k: linha[k] for k in ("posicao", "posicao_oficial", "premio")}

    return {"participantes": lista, "confrontos": confrontos, "ranking": ranking, "avisos": avisos,
            "volumes": volumes_por_nivel(estrutura, volumes, meses, mes_do_dia)}
