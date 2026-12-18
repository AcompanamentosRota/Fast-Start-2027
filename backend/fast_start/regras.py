"""
regras.py — TODAS as regras do Fast Start 2027 num lugar só.

Mudou uma regra (faixa de pontos, gatilho, pilar, prêmio)? Ajuste AQUI, e só aqui.
Fonte: apresentação "Fast Start 2027" (dez/2026).
"""

# ------------------------------------------------------------------ período
MESES_DO_INCENTIVO = ["202701", "202702", "202703", "202704"]
NOMES_MES = {"01": "Jan", "02": "Fev", "03": "Mar", "04": "Abr", "05": "Mai", "06": "Jun",
             "07": "Jul", "08": "Ago", "09": "Set", "10": "Out", "11": "Nov", "12": "Dez"}

# Gerências: as 12 gerências comerciais (agrupadas), com o nome da praça
GC_NOMES = {
    "G1": "Goiânia 01", "G2": "Goiânia 02", "G3": "Goiânia 03", "AP": "Aparecida", "AN": "Anápolis",
    "AT": "Atacados", "RV": "Rio Verde", "SL": "São Luís", "IT_MO": "Itumbiara / Morrinhos",
    "PA_DI": "Palmas / Dianópolis", "UR_RI": "Uruaçu / Rialma", "GU_PO": "Gurupi / Porangatu",
}

# ------------------------------------------------------------------ pilares
# id usado nos JSONs -> nome exibido e agrupador(es) do Datasphere (grafia exata, vai no $filter).
# "missoes" não vem do Datasphere: vem do arquivo config/missoes.json (até existir uma fonte oficial).
PILARES = {
    "sabores":      {"nome": "Volume Sabores",      "agrupadores": ["Sabores Tt"]},
    "retornaveis":  {"nome": "Volume Retornáveis",  "agrupadores": ["Refrigerantes Retornavel"]},
    "refri_single": {"nome": "Volume Refri Single", "agrupadores": ["Refrigerantes Individual"]},
    "sucos":        {"nome": "Volume Sucos",        "agrupadores": ["Sucos"]},
    "powerade":     {"nome": "Volume Powerade",     "agrupadores": ["Powerade"]},
    "aperitivos":   {"nome": "Volume Aperitivos",   "agrupadores": ["Aperitivo"]},
    "missoes":      {"nome": "Missões Guiadas",     "agrupadores": []},
}
# Gatilho de volume: categoria Refrigerantes inteira (não é pilar; não soma com os pilares)
REFRIGERANTES = {"id": "refrigerantes", "nome": "Volume Refrigerantes", "agrupadores": ["Refrigerantes"]}

# Produtos da conferência de volumes (api/v1/volumes.json): os 6 pilares de volume + Refrigerantes, para todos os níveis
PRODUTOS_VOLUME = ["sabores", "retornaveis", "refri_single", "sucos", "powerade", "aperitivos", "refrigerantes"]

# Cargos e seus 5 pilares (ordem de exibição)
CARGOS = {
    "gc":                   "Gerente Comercial",
    "sv_mista":             "Supervisor Mista",
    "sv_segmentada":        "Supervisor Segmentada",
    "consultor_mista":      "Consultor Mista",
    "consultor_segmentada": "Consultor Segmentada",
}
PILARES_POR_CARGO = {
    "gc":                   ["sabores", "retornaveis", "sucos", "powerade", "aperitivos"],
    "sv_mista":             ["sabores", "retornaveis", "sucos", "powerade", "aperitivos"],
    "sv_segmentada":        ["sabores", "refri_single", "powerade", "sucos", "aperitivos"],
    "consultor_mista":      ["sabores", "retornaveis", "sucos", "powerade", "missoes"],
    "consultor_segmentada": ["sabores", "refri_single", "powerade", "sucos", "missoes"],
}
# GC AT (Atacados): Refri Single no lugar de Retornáveis
GC_TROCA_PILAR = {"AT": {"retornaveis": "refri_single"}}
# Os pilares dos consultores podem mudar no mês ("definidos no início do mês e divulgados na 1ª semana"):
# a troca do mês fica em config/pilares.json e substitui a lista acima só naquele mês.

# ------------------------------------------------------------------ pontuação
# % sobre a meta do mês (TT mês), SEM arredondar: abaixo de 90 = 0; de 90 até antes de 100 = 2;
# de 100 até antes de 105 = 3; 105 ou mais = 5. Ex.: 89,999% vale 0 e 104,999% vale 3.
# A tela mostra o % truncado em 1 casa, mas a conta usa o valor exato.
FAIXAS = [  # (a partir de %, inclusive; pontos), da maior para a menor
    (105.0, 5),
    (100.0, 3),
    (90.0, 2),
]
PONTOS_CONFRONTO = 5  # quem vence o confronto leva +5 pontos no mês

# ------------------------------------------------------------------ gatilhos
GATILHO_VOLUME_PCT = 95.0  # % de Refrigerantes (mês para consultor; acumulado para GC e SV)
GATILHO_PONTOS = {          # mínimo de pontos para entrar na premiação
    "gc": 70, "sv_mista": 70, "sv_segmentada": 70,        # acumulado jan-abr
    "consultor_mista": 15, "consultor_segmentada": 15,     # todo mês (zera a cada mês)
}
PONTOS_ACOMPANHANTE_GC = 80  # GC com 80 pontos ganha +1 acompanhante na viagem

# ------------------------------------------------------------------ premiação (posição oficial -> prêmio)
PREMIOS = {
    "gc": {
        1: "Viagem internacional + voucher de R$ 7.000",
        2: "Viagem internacional + voucher de R$ 4.000",
        3: "Viagem internacional + voucher de R$ 3.000",
        4: "Viagem internacional",
        5: "iPhone 18 Pro Max + R$ 2.000 em produtos",
        6: "iPhone 18 Pro Max",
    },
    "sv_mista": {**{p: "Premiação dos 3 primeiros (a definir)" for p in range(1, 4)},
                 **{p: "Premiação do 4º ao 12º (a definir)" for p in range(4, 13)}},
    "sv_segmentada": {p: "Premiação dos 2 primeiros (a definir)" for p in range(1, 3)},
    "consultor_mista": {p: "Produtos (valor a definir)" for p in range(1, 41)},
    "consultor_segmentada": {p: "Produtos (valor a definir)" for p in range(1, 11)},
}


def pontos_da_faixa(pct: float | None) -> int:
    """% do pilar (exato, sem arredondar) -> pontos. Sem % (sem meta ou sem dado) não pontua."""
    if pct is None:
        return 0
    for minimo, pontos in FAIXAS:
        if pct >= minimo:
            return pontos
    return 0


def rotulo_mes(anomes: str) -> str:
    return f"{NOMES_MES[anomes[4:]]}/{anomes[2:4]}"
