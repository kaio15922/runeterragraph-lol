# ⚔️ RuneterraGraph

**Análise de Sinergias e Matchups de Campeões (Selva e Meio) em League of Legends com GraphRAG**

Projeto desenvolvido para a disciplina de **Sistemas Baseados em Conhecimento (SBC)** do Centro de Informática da **Universidade Federal da Paraíba (UFPB)**.

---

## 🎯 Sobre o Projeto

A sinergia entre o caçador (*Selva*) e o jogador da rota do *Meio* define grande parte do controle de objetivos e das iniciações no início das partidas de League of Legends. Enquanto modelos de linguagem tradicionais (LLMs) frequentemente alucinam interações entre habilidades ou falham em raciocínios de múltiplos saltos, o **RuneterraGraph** combina um **Grafo de Conhecimento em Memgraph** com uma arquitetura **GraphRAG (LangGraph + Gemini)**.

O sistema traduz perguntas em linguagem natural para consultas **Cypher** somente leitura, extrai estritamente o subgrafo relevante e gera respostas justificadas apenas pelas relações modeladas e inferidas no banco.

---

## 🏗️ Arquitetura e Stack

* **Banco de Grafos:** [Memgraph](https://memgraph.com/) (`memgraph-platform` via Docker, incluindo o Memgraph Lab na porta `3000`)
* **Linguagem de Consulta:** Cypher (via driver Bolt `neo4j`)
* **Pipeline ETL:** Python (`requests`, Data Dragon API da Riot Games + curadoria manual baseada na LoL Wiki)
* **Orquestração GraphRAG:** LangGraph & LangChain (`langchain-google-genai`)
* **LLM:** Google Gemini (`gemini-3.5-flash-lite` / `gemini-2.5-flash`)
* **Interface:** Streamlit (com painel de auditoria da query Cypher e do subgrafo retornado)

---

## 🕸️ Modelagem do Grafo

### Nós
* `(:Campeao {id, nome, titulo, recurso, patch, vida_base, armadura_base, resistencia_magica_base, dano_ataque_base, velocidade_ataque_base, velocidade_movimento, alcance_ataque, dificuldade})`
* `(:Habilidade {id, nome, tecla, descricao, exige_mecanica})`
* `(:Classe {nome})`
* `(:Rota {nome})`
* `(:TipoDano {nome})`
* `(:Mecanica {nome})`

### Relações e Inferência
* `(:Campeao)-[:EXERCE]->(:Classe)`
* `(:Campeao)-[:JOGA_EM]->(:Rota)`
* `(:Campeao)-[:CAUSA]->(:TipoDano)`
* `(:Campeao)-[:TEM_HABILIDADE]->(:Habilidade)-[:APLICA]->(:Mecanica)`
* `(:Campeao)-[:TEM_VANTAGEM_SOBRE {motivo, origem}]->(:Campeao)` *(curadoria de matchups)*
* `(:Campeao)-[:TEM_SINERGIA_COM {motivo, origem}]->(:Campeao)` *(curada manualmente em `data/curated/sinergias.csv` ou gerada automaticamente via regras de inferência em Cypher, conectando habilidades que aplicam mecânicas como `Knock-up` a campeões aliados cujas habilidades exigem o alvo no ar)*

---

## 📂 Estrutura do Repositório

```text
runeterragraph-lol/
├── cypher/
│   ├── 01_schema.cypher        # Constraints e índices do banco
│   └── 03_inferencia.cypher    # Regras Cypher de inferência de sinergia
├── data/
│   ├── raw/                    # Dados brutos extraídos da Riot Data Dragon
│   └── curated/                # Dados curados (rotas, mecânicas, matchups e sinergias)
├── docs/
│   └── Relatorio_RuneterraGraph.pdf
├── src/
│   ├── etl/                    # Extração, transformação, carga idempotente e validação
│   └── graphrag/               # Conexão segura, grafo LangGraph e interface Streamlit
├── docker-compose.yml
├── .env.example
└── requirements.txt
```

---

## 🚀 Como Executar

### 1. Pré-requisitos
* Python 3.11+
* Docker e Docker Compose
* Chave de API gratuita do [Google AI Studio](https://aistudio.google.com/)

### 2. Clonar e configurar o ambiente
```bash
git clone https://github.com/kaio15922/runeterragraph-lol.git
cd runeterragraph-lol

python -m venv .venv   # no macOS/Linux use python3
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
```

Crie o arquivo `.env` a partir do exemplo e preencha sua chave da API:
```bash
cp .env.example .env
```

### 3. Subir o Memgraph
```bash
docker compose up -d
```
* **Protocolo Bolt:** `bolt://localhost:7687`
* **Memgraph Lab (visualização do grafo):** `http://localhost:3000`

### 4. Carregar os dados (ETL + Inferência)
Execute o pipeline completo a partir da raiz do projeto para popular o grafo e rodar as regras de inferência:
```bash
python -m src.etl.pipeline --reset
```
*(Para recargas posteriores sem apagar o banco, omita a flag `--reset`.)*

### 5. Iniciar a interface GraphRAG
```bash
streamlit run src/graphrag/app.py
```

---

## 💬 Exemplos de Perguntas Suportadas

* *"Quais caçadores aplicam knock-up e têm sinergia com Yasuo no meio?"*
* *"Contra quem o Yasuo tem vantagem e qual o motivo?"*
* *"Quais campeões jogam na Selva, pertencem à classe Tanque e causam dano mágico?"*
* *"Qual a sinergia entre Jinx e Thresh?"* *(Teste de bloqueio anti-alucinação para campeões fora do domínio Selva/Meio)*

---

## 👥 Autores

* **Kaio Renato de Melo Marinho**
* **João Paulo Leal Alves Borges**
