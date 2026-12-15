# ETL — Engenharia de Conhecimento (Pessoa A)

Extrai os campeões da Riot Data Dragon (patch fixado), junta com a curadoria
da LoL Wiki e carrega tudo no Memgraph de forma idempotente, seguindo o
contrato de `cypher/01_schema.cypher`.

## Como rodar

Na raiz do repositório, com `docker compose up -d` rodando:

```bash
pip install -r requirements.txt
cp .env.example .env            # se ainda não tiver

# 1ª vez: baixa da Data Dragon, apaga o mock e carrega a base real
python -m src.etl.pipeline --reset

# depois de editar algum CSV (pode repetir à vontade, usa MERGE)
python -m src.etl.pipeline --skip-extract

# só checar se a curadoria está consistente, sem tocar no banco
python -m src.etl.pipeline --skip-extract --dry-run

# só as checagens pós-carga
python -m src.etl.validate
```

Testes (sem rede e sem Memgraph): `python -m pytest tests/etl -q`

Depois da primeira extração, façam commit de `data/raw/14.24.1_pt_BR/`, assim
quem clonar o repositório consegue carregar a base com `--skip-extract`, sem precisar de rede.

## Arquivos

| Arquivo | O que faz |
|---|---|
| `extract_ddragon.py` | Baixa `champion/<Id>.json` (pt_BR) de cada campeão de `campeoes.csv` para `data/raw/<versao>_<lang>/`, com cache e retentativas |
| `transform.py` | Junta Data Dragon + CSVs, limpa o HTML das descrições, valida tudo contra o vocabulário e monta as linhas da carga |
| `load_memgraph.py` | Aplica o schema, carrega com `UNWIND` + `MERGE` e roda `cypher/03_inferencia.cypher` |
| `validate.py` | Contagens, contrato, compara as sinergias do banco com as esperadas e roda a consulta-exemplo da proposta |
| `vocabulario.py` | Textos fixos de Rota, Classe, TipoDano, Mecanica (a Pessoa B pode importar para o prompt) |
| `pipeline.py` | Executa tudo em sequência |

## Curadoria (`data/curated/`)

- `campeoes.csv` — `id` da Data Dragon (ex.: `LeeSin`), `rotas` e `tipo_dano` (vários valores separados por `|`).
- `habilidades_mecanicas.csv` — uma linha por (habilidade, mecânica). `tecla` ∈ P/Q/W/E/R.
  `aplica` gera `(:Habilidade)-[:APLICA]->(:Mecanica)`; `exige` preenche `Habilidade.exige_mecanica`.
- `matchups.csv` — gera `TEM_VANTAGEM_SOBRE {motivo}`.
- `sinergias.csv` — sinergias curadas à mão (`TEM_SINERGIA_COM {motivo}`), para as
  combinações que a regra não captura (ex.: controle de grupo do caçador que
  prepara o dano em área do Meio). Têm prioridade sobre as inferidas.

Qualquer texto fora do vocabulário (ex.: `Knockup` em vez de `Knock-up`) faz
a ETL parar com a linha exata do erro, antes de chegar ao banco.

## Convenções que a Pessoa B precisa saber

- `Campeao.nome` vem da Data Dragon em pt_BR (`"Lee Sin"`, `"Nunu e Willump"`); `Campeao.id` é o id da Data Dragon (`"LeeSin"`).
- `Habilidade.id` = `<idCampeao>_<tecla>` (`Yasuo_R`, `LeeSin_P`); `Habilidade.tecla` ∈ `Passiva, Q, W, E, R`.
- `Campeao.patch` = `"14.24"`.
- Atributos base da Data Dragon como propriedades extras de `Campeao`:
  `vida_base`, `armadura_base`, `resistencia_magica_base`, `dano_ataque_base`,
  `velocidade_ataque_base`, `velocidade_movimento`, `alcance_ataque`, `dificuldade` (0–10).
- "Knock-up" cobre todo efeito que deixa o alvo no ar, seja arremesso para cima ou para trás. É o que habilita o Último Suspiro do Yasuo.
- `TEM_SINERGIA_COM` e `TEM_VANTAGEM_SOBRE` ganharam a propriedade extra
  `origem` (`"inferencia"` / `"curadoria"`), que a ETL usa para recarregar
  sem duplicar. `motivo` continua como no contrato.

## Regra de inferência

Se uma habilidade do aliado exige uma mecânica e outro campeão aplica essa
mecânica, cria `(fonte)-[:TEM_SINERGIA_COM {motivo}]->(aliado)`, desde que os
dois possam jogar em rotas diferentes (dois campeões só de Meio não entram no
mesmo time). Com a curadoria atual isso gera 9 sinergias com o Yasuo
(Lee Sin, Jarvan IV, Sejuani, Nunu, Vi, Rammus, Zac, Xin Zhao, Gragas).
Somando as 4 de `sinergias.csv`, o grafo fica com 13 sinergias.

Diferenças em relação ao mock: Malphite aparece só no Meio, porque ele não joga na selva de verdade. O escudo do
Yasuo está na passiva, e não na W. A Q dele usa o id `Yasuo_Q`, e não `Yasuo_Q3`.
