"""
gerar_api.py — Gera a API do Fast Start 2027 (o programa principal).

Uso (de dentro da pasta backend, com o .venv ativo):
    python scripts\\gerar_api.py                              # meses do incentivo até o mês atual
    python scripts\\gerar_api.py --meses 202611,202612        # teste com meses que já têm dados
    python scripts\\gerar_api.py --saida C:\\temp\\api-teste   # grava em outra pasta

Passo a passo do que acontece:
    1. decide os meses (fechado = mês que já acabou; parcial = mês atual);
    2. busca no Datasphere a estrutura (rota -> SV -> GC) e o meta x realizado de cada mês;
    3. lê os ajustes manuais (config/);
    4. calcula pontos, confrontos, gatilhos e ranking;
    5. grava os JSONs em api/v1/.
"""
import argparse
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # deixa importar conexao/ e fast_start/
sys.stdout.reconfigure(encoding="utf-8")

from fast_start import calculo, datasphere, regras, saida  # noqa: E402

BRASILIA = timezone(timedelta(hours=-3))


def decidir_meses(lista: str | None, agora: datetime) -> dict[str, str]:
    atual = agora.strftime("%Y%m")
    meses = [m.strip() for m in lista.split(",")] if lista else regras.MESES_DO_INCENTIVO
    meses = sorted(m for m in meses if m <= atual)
    return {m: ("parcial" if m == atual else "fechado") for m in meses}


def main() -> None:
    args = argparse.ArgumentParser(description="Gera a API do Fast Start 2027")
    args.add_argument("--meses", help="meses AAAAMM separados por vírgula (padrão: jan a abr/2027)")
    args.add_argument("--saida", default=str(saida.PASTA_API), help="pasta da API (padrão: api/ do projeto)")
    a = args.parse_args()

    inicio, agora = time.time(), datetime.now(BRASILIA)
    situacao = decidir_meses(a.meses, agora)
    if not situacao:
        raise SystemExit("Nenhum mês para calcular ainda (o incentivo começa em jan/2027). "
                         "Para testar, use --meses 202611,202612.")
    print(f"Meses: {situacao}")

    dados = datasphere.buscar(list(situacao), agora.date())
    print(f"Datasphere: {len(dados['estrutura'])} rotas em {time.time() - inicio:.1f}s")

    resultado = calculo.calcular(dados["estrutura"], dados["volumes"], saida.ler_ajustes(), situacao,
                                 dados["mes_do_dia"])
    avisos = resultado["avisos"]
    arquivos = saida.montar_arquivos(resultado, situacao, agora, avisos)
    pasta = saida.gravar(arquivos, Path(a.saida))

    for aviso in avisos:
        print("AVISO:", aviso[:300])
    print(f"API gravada em {pasta} ({len(arquivos)} arquivos) em {time.time() - inicio:.1f}s")


if __name__ == "__main__":
    main()
