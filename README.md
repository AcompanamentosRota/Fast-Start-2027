# Fast Start 2027 — API (back-end)

Gera a API do incentivo Fast Start 2027 (jan a abr/2027): meta x realizado de cada pilar, pontos, confrontos,
gatilhos e ranking de Gerentes, Supervisores e Consultores, lendo os dados do SAP Datasphere.
A tela fica com outra pessoa; o contrato está em [API.md](API.md).

## Como rodar

```powershell
cd backend
.\.venv\Scripts\Activate.ps1                              # sempre, ao abrir um terminal novo
pip install -r requirements.txt                           # só na primeira vez
python scripts\gerar_api.py                               # meses do incentivo até hoje -> api/v1/
python scripts\gerar_api.py --meses 202611,202612         # teste com meses que já têm dados
python -m unittest discover -s tests -v                   # testes do cálculo (sem rede)
python scripts\servir.py                                  # tela de conferência em http://localhost:8000/painel/
```

A **tela de conferência de volumes** (`painel/index.html`) serve só para conferir meta x realizado com o SAC: total da
empresa (todos os meses), gerência, supervisor e rota (com busca, filtro de gerência, mês, total das linhas filtradas e
exportação CSV), e detalhe mês a mês ao clicar numa linha. Não mostra pontos nem ranking: a tela do incentivo é da Karen.
Atalhos pelo endereço: `#nivel=rotas`, `#nivel=supervisores&detalhe=SV.G1.1`.

O `.env` fica em `backend/.env` (modelo em `backend/.env.example`). Nunca envie esse arquivo para o GitHub.

## Estrutura (e ordem sugerida para estudar)

| # | Arquivo | O que faz |
|---|---|---|
| 1 | `backend/scripts/testar_token.py` | Seu primeiro script: pede o token |
| 2 | `backend/scripts/primeira_consulta.py` | Sua primeira consulta de dados |
| 3 | `backend/conexao/config.py` | Lê o `.env` e avisa quando falta chave |
| 4 | `backend/conexao/autenticacao.py` | Token com cache (pede outro só quando vence) |
| 5 | `backend/conexao/odata.py` | Consulta OData: token, novas tentativas, paginação e consultas em paralelo |
| 6 | `backend/fast_start/regras.py` | **Todas as regras do incentivo** (pilares, faixas, gatilhos, prêmios) |
| 7 | `backend/fast_start/datasphere.py` | Quais colunas e filtros usar; monta rota -> SV -> GC e o meta x realizado |
| 8 | `backend/fast_start/calculo.py` | O motor: %, pontos, confrontos, gatilhos e ranking (sem rede) |
| 9 | `backend/fast_start/saida.py` | Lê os ajustes de `config/` e grava os JSONs |
| 10 | `backend/scripts/gerar_api.py` | O programa principal, que junta tudo |
| 11 | `backend/tests/test_calculo.py` | Testes com dados inventados: ótimo para entender as regras |

## Ajustes manuais (`config/`)

| Arquivo | Para quê |
|---|---|
| `canais.json` | Canal (Mista/Segmentada) de cada rota e, se precisar, de um SV. Importado do Incentivo-Q4 por `scripts/importar_canais_q4.py` |
| `missoes.json` | % de Missões Guiadas por rota e mês: `{"202701": {"111": 100.0}}`. Sem dado, o pilar não pontua |
| `confrontos.json` | `[{"mes": "202701", "desafiante": "SV.G1.1", "desafiado": "SV.PA.4", "pilar": "sucos"}]` (GC: `"G1"`, `"AT"`...) |
| `pilares.json` | Troca de pilares de um cargo num mês: `{"202702": {"consultor_mista": ["sabores", "retornaveis", "sucos", "powerade", "missoes"]}}` |

## Regras de volume (iguais ao SAC e ao Incentivo-Q4)

- **Meta:** `META_VOLUME` da rota, pela chave da meta.
- **Realizado:** `FX_VOL_PADRAO_FAT` com NF Acertado, Meta Neg ou Em Aberto. Pedido online só entra com status "Inc. e Exp.".
- **Conferência:** feita em 18/12/2026 contra a API do Incentivo-Q4, em nov/26 e dez/26, nos 7 agrupadores. A meta é idêntica, e o realizado difere menos de 0,03%. A diferença vem das vendas de rotas eventuais (EV*), que o Q4 soma na gerência e aqui ficam de fora.

## Premissas a confirmar com o Back Office

1. **Gerentes:** são as 12 gerências comerciais agrupadas (IT/MO, PA/DI, UR/RI e GU/PO contam como uma só).
2. **Canal do SV:** é o da maioria das rotas da mesa, a menos que `config/canais.json` diga outro. Com empate ou sem rota com canal, o SV fica fora do ranking (são 13 SVs hoje, provavelmente os Estratégicos).
3. **Rotas sem canal:** somam no SV e no GC, mas não pontuam como consultor.
4. **Confrontos:** os +5 só contam depois que o mês fecha. Quem perde não perde pontos. Em caso de empate, ninguém ganha.
5. **Meses e estrutura:** um mês passado é tratado como "fechado". A estrutura (rota -> SV -> GC) é sempre a de hoje.
6. **Fontes ainda pendentes:** Missões Guiadas ainda não têm fonte (por enquanto vêm do `config/missoes.json`). Os valores dos prêmios de SV e consultor estão "a definir".
