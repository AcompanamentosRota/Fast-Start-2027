# API Fast Start 2027

Este é o contrato da API para quem vai construir a tela. A API é um conjunto de arquivos JSON estáticos na pasta `api/v1/`.
Leia sempre com caminho relativo:

```js
const BASE = "./api/v1/";
const index = await fetch(BASE + "index.json", { cache: "no-cache" }).then(r => r.json());
```

> **Até janeiro/2027**, a pasta `api/v1/` traz **novembro e dezembro/2026 como exemplo** (dados reais), para a tela
> ser construída. A partir de janeiro, ela passa a trazer só os meses do incentivo (jan a abr/2027).

## Arquivos

| Arquivo | O que tem |
|---|---|
| `index.json` | Leia primeiro. Data da atualização, meses (fechado/parcial), pilares, pilares de cada cargo, faixas de pontos, gatilhos, prêmios, gerências e avisos. |
| `gerentes.json` | As 12 gerências: pilares e pontos por mês, acumulado, gatilhos e posição no ranking. |
| `supervisores.json` | Cada SV, com canal (Mista/Segmentada), gerência e rotas da mesa. |
| `consultores.json` | Cada rota/consultor, com canal, SV e gerência. Ranking **mensal**. |
| `ranking.json` | Ranking pronto, já ordenado: `gc`, `sv_mista`, `sv_segmentada` (período), `consultor_mista` e `consultor_segmentada` (por mês). |
| `confrontos.json` | Confrontos cadastrados, com o % de cada lado e o vencedor. |
| `volumes.json` | Conferência de volume, sem regras de incentivo: meta, realizado e % dos 7 produtos (`index.json → produtos_volume`) em `empresa`, `gerencias[]`, `supervisores[]` e `rotas[]`, no formato `meses[AAAAMM][produto] = {meta, realizado, pct}`. No mês em andamento, cada produto traz também `meta_dia` (META_RECUPERAVEL_ROTA de hoje) e `hoje` (pedidos de hoje, "Inc. e Exp.", ainda fora do realizado), e o `pct` passa a ser (realizado + hoje) ÷ meta. |

## Cargos e pilares

| Cargo (`cargo`) | Pilares |
|---|---|
| `gc` | sabores, retornaveis, sucos, powerade, aperitivos (**GC AT**: refri_single no lugar de retornaveis) |
| `sv_mista` | sabores, retornaveis, sucos, powerade, aperitivos |
| `sv_segmentada` | sabores, refri_single, powerade, sucos, aperitivos |
| `consultor_mista` | sabores, retornaveis, sucos, powerade, missoes |
| `consultor_segmentada` | sabores, refri_single, powerade, sucos, missoes |

Use os pilares que vêm **em cada participante** (`meses[AAAAMM].pilares`), e não uma lista fixa na tela. Eles já
consideram a troca do GC AT e as trocas do mês.

`cargo: null` quer dizer que o participante está **sem canal**: rota sem canal ou SV sem canal definido. Ele aparece com o
volume, mas sem pontos e fora do ranking. O motivo vem em `index.json → avisos`.

## Participante (mesmo formato em gerentes, supervisores e consultores)

```json
{
  "id": "SV.G1.1",
  "nome": "Warley Rodrigues Da Mota",
  "canal": "Mista",
  "cargo": "sv_mista",
  "sv": "SV.G1.1",
  "gc": "G1",
  "rotas": ["111", "112"],
  "meses": {
    "202701": {
      "pilares": {
        "sabores": { "meta": 125331.4, "realizado": 113758.5, "pct": 90.77, "pontos": 2, "situacao": "ok" }
      },
      "refrigerantes": { "meta": 495000.0, "realizado": 504804.2, "pct": 101.98 },
      "pontos_pilares": 9,
      "pontos_confrontos": 5,
      "pontos": 14
    }
  },
  "acumulado": {
    "pontos": 14,
    "refrigerantes": { "meta": 495000.0, "realizado": 504804.2, "pct": 101.98 },
    "gatilho_pontos": false,
    "gatilho_volume": true,
    "elegivel": false
  },
  "ranking": { "posicao": 3, "posicao_oficial": null, "premio": null }
}
```

- **`pct`**: realizado ÷ meta × 100, **sem arredondar** (valor exato, ex.: `89.9955`). Vale `null` quando não há meta.
  - Pontos, gatilho de 95%, confrontos e desempates usam esse valor exato.
  - A tela mostra o % **truncado em 1 casa** (corta, não arredonda): `89.9955` aparece como 89,9% e não pontua.
  - Faixas: abaixo de 90% = 0; ≥ 90% = 2; ≥ 100% = 3; ≥ 105% = 5 (`index.json → faixas`, `a_partir_de_pct` inclusive).
- **`meta`** e **`realizado`**: com 1 casa, só para exibição; o `pct` é calculado com os volumes sem arredondar.
- **`situacao` do pilar**:
  - `ok`;
  - `sem_meta`: a rota não tem meta no pilar, então não pontua;
  - `sem_dados`: Missões Guiadas sem resultado informado, então não pontua;
  - `sem_canal`.
- **`refrigerantes`**: é o **gatilho de volume** (≥ 95%) e o desempate. Não é pilar e não pontua.
- **`acumulado`** (só GC e SV): soma dos pontos dos meses e % de Refrigerantes acumulado (realizado ÷ meta somados).
  - `gatilho_pontos`: pelo menos 70 pontos.
  - `gatilho_volume`: Refrigerantes ≥ 95%.
  - `elegivel`: os dois gatilhos.
  - Só no GC, `acompanhante`: 80 pontos ou mais, com o GC elegível.
- **Consultor**: não tem `acumulado`, porque a pontuação zera todo mês. Cada mês traz `gatilho_pontos` (≥ 15),
  `gatilho_volume`, `elegivel` e `ranking`.
- **`ranking`**:
  - `posicao` numera todos.
  - `posicao_oficial` e `premio` aparecem só para quem é elegível; para os outros, são `null`.

## Ranking (`ranking.json`)

```json
{
  "gc": [ { "posicao": 1, "posicao_oficial": 1, "premio": "Viagem internacional + voucher de R$ 7.000", "id": "G2", "nome": "Goiânia 02" } ],
  "consultor_mista": { "202701": [ { "posicao": 1, "posicao_oficial": 1, "premio": "...", "id": "P21", "nome": "..." } ] }
}
```

A ordem é por pontos, do maior para o menor. O desempate é pelo maior % de Refrigerantes.

## Confrontos (`confrontos.json`)

```json
{ "mes": "202701", "nivel": "sv", "pilar": "sucos",
  "desafiante": { "id": "SV.G1.1", "nome": "...", "pct": 101.2, "refrigerantes_realizado": 504804.2 },
  "desafiado":  { "id": "SV.PA.4", "nome": "...", "pct": 97.5, "refrigerantes_realizado": 487120.0 },
  "criterio": "pilar", "vencedor": "SV.G1.1", "liderando": null, "pontos": 5, "situacao": "encerrado" }
```

Vence quem tiver o maior `pct` (exato) no pilar do desafio. Se o `pct` for exatamente igual, vence o maior **volume**
realizado de Refrigerantes no mês do confronto (`refrigerantes_realizado`, volume absoluto, não o %); nesse caso `criterio` = `"refrigerantes"`. Sem vencedor
(empate ou sem dados), `criterio` é `null`.

`situacao` pode ser:
- `encerrado`: mês fechado, o vencedor levou +5;
- `em_andamento`: mês atual, `liderando` mostra quem está na frente e os pontos ainda não contam;
- `empate`: mesmo % no pilar e mesmo volume de Refrigerantes no mês;
- `sem_dados`;
- `invalido`: o `motivo` explica.

## Meses

`index.json → meses`: `[{ "anomes": "202701", "rotulo": "Jan/27", "situacao": "fechado" | "parcial" }]`.
- Um mês **parcial** é o mês atual: o realizado vai até ontem.
