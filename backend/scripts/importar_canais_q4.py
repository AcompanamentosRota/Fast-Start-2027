"""
importar_canais_q4.py — Cria o config/canais.json a partir da base de canais do projeto Incentivo-Q4.

Uso único (ou quando o Q4 atualizar os canais):
    python scripts\\importar_canais_q4.py
Depois disso, o config/canais.json é do Fast Start: ajuste à mão quando uma rota mudar de canal.
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
PROJETO = Path(__file__).resolve().parents[2]
Q4 = PROJETO.parent / "Incentivo-Q4"


def codigo_sv(valor: str) -> str:
    return " ".join(valor.split()).upper().replace(" ", "")


def main() -> None:
    base = json.loads((Q4 / "painel-q4/data/data.json").read_text(encoding="utf-8"))
    ajustes = json.loads((Q4 / "frontend/ajustes.json").read_text(encoding="utf-8"))
    rotas = {r["rota"]: r["canal"] for r in base["rotas"] if r.get("canal") in ("Mista", "Segmentada")}
    for rota, c in ajustes.get("canais", {}).items():
        if c.get("canal") in ("Mista", "Segmentada"):
            rotas[rota] = c["canal"]
    svs = {codigo_sv(sv): c for sv, c in ajustes.get("canaisSV", {}).items() if c in ("Mista", "Segmentada")}
    destino = PROJETO / "config/canais.json"
    destino.parent.mkdir(exist_ok=True)
    conteudo = {"_fonte": f"Incentivo-Q4 (base de {base['meta'].get('corte')} + ajustes do admin)",
                "rotas": dict(sorted(rotas.items())), "supervisores": svs}
    destino.write_text(json.dumps(conteudo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{destino}: {len(rotas)} rotas, {len(svs)} SVs com canal")


if __name__ == "__main__":
    main()
