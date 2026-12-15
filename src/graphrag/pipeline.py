import os
import re
from typing import TypedDict
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END

from db import MemgraphCliente

load_dotenv()

db = MemgraphCliente()
dominio_atual = db.obter_valores_dominio()

SCHEMA_CONTEXT = f"""
Você é um especialista em Cypher para o banco Memgraph (League of Legends - Selva e Meio).
Converta a pergunta do usuário em UMA consulta Cypher válida de leitura (apenas MATCH, WHERE, RETURN).

SCHEMA DO GRAFO:
Nós e Propriedades:
- (:Campeao {{id, nome, titulo, recurso, patch, vida_base, armadura_base, resistencia_magica_base, dano_ataque_base, velocidade_ataque_base, velocidade_movimento, alcance_ataque, dificuldade}})
- (:Habilidade {{id, nome, tecla, descricao, exige_mecanica}})
- (:Classe {{nome}}) -> valores existentes no banco: {dominio_atual.get("classes", [])}
- (:Rota {{nome}}) -> valores existentes no banco: {dominio_atual.get("rotas", [])}
- (:TipoDano {{nome}}) -> valores existentes no banco: {dominio_atual.get("tipos_dano", [])}
- (:Mecanica {{nome}}) -> valores existentes no banco: {dominio_atual.get("mecanicas", [])}

Relações:
- (:Campeao)-[:EXERCE]->(:Classe)
- (:Campeao)-[:JOGA_EM]->(:Rota)
- (:Campeao)-[:CAUSA]->(:TipoDano)
- (:Campeao)-[:TEM_HABILIDADE]->(:Habilidade)-[:APLICA]->(:Mecanica)
- (:Campeao)-[:TEM_SINERGIA_COM {{motivo}}]->(:Campeao)
- (:Campeao)-[:TEM_VANTAGEM_SOBRE {{motivo}}]->(:Campeao)

REGRAS OBRIGATÓRIAS:
1. Retorne APENAS o código Cypher puro, sem explicações e sem blocos ```cypher.
2. Sempre compare strings de nomes usando toLower() (ex: toLower(c.nome) = toLower("Yasuo")).
3. Sempre retorne propriedades legíveis (nomes, teclas, motivos) no RETURN, nunca apenas nós inteiros.
4. Sempre adicione LIMIT 15 ao final das consultas que listam múltiplos campeões ou habilidades.

EXEMPLOS:
Pergunta: "Quais caçadores aplicam knock-up e têm sinergia com Yasuo no meio?"
Cypher:
MATCH (jg:Campeao)-[:JOGA_EM]->(:Rota {{nome: "Selva"}}),
      (jg)-[:TEM_HABILIDADE]->(h:Habilidade)-[:APLICA]->(m:Mecanica {{nome: "Knock-up"}}),
      (jg)-[s:TEM_SINERGIA_COM]->(mid:Campeao)-[:JOGA_EM]->(:Rota {{nome: "Meio"}})
WHERE toLower(mid.nome) = toLower("Yasuo")
RETURN jg.nome AS Cacador, h.nome AS Habilidade, h.tecla AS Tecla, m.nome AS Mecanica, s.motivo AS MotivoSinergia
LIMIT 15;

Pergunta: "Contra quem o Yasuo tem vantagem e por quê?"
Cypher:
MATCH (c1:Campeao)-[v:TEM_VANTAGEM_SOBRE]->(c2:Campeao)
WHERE toLower(c1.nome) = toLower("Yasuo")
RETURN c1.nome AS Campeao, c2.nome AS Oponente, v.motivo AS MotivoVantagem
LIMIT 15;

Pergunta: "Quais caçadores causam dano mágico e pertencem à classe Tanque?"
Cypher:
MATCH (c:Campeao)-[:JOGA_EM]->(:Rota {{nome: "Selva"}}),
      (c)-[:CAUSA]->(td:TipoDano),
      (c)-[:EXERCE]->(cl:Classe)
WHERE toLower(td.nome) = toLower("Mágico") AND toLower(cl.nome) = toLower("Tanque")
RETURN c.nome AS Campeao, td.nome AS TipoDano, cl.nome AS Classe
LIMIT 15;
"""


class GraphRAGState(TypedDict):
    pergunta: str
    cypher_query: str
    subgrafo: list[dict]
    erro: str | None
    tentativas: int
    resposta: str


llm = ChatGoogleGenerativeAI(
    model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
    temperature=0,
)


def _extrair_texto(conteudo) -> str:
    if isinstance(conteudo, str):
        return conteudo
    if isinstance(conteudo, list):
        partes = []
        for item in conteudo:
            if isinstance(item, str):
                partes.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                partes.append(item.get("text", ""))
        return "".join(partes)
    return str(conteudo)


def _limpar_cypher(conteudo) -> str:
    texto = _extrair_texto(conteudo)
    texto = re.sub(r"```(?:cypher)?", "", texto, flags=re.IGNORECASE).strip()
    return texto.strip("`").strip()


def gerar_cypher(state: GraphRAGState) -> dict:
    mensagens = [SystemMessage(content=SCHEMA_CONTEXT)]

    if state.get("erro"):
        prompt_usuario = (
            f"Pergunta: {state['pergunta']}\n"
            f"Sua query anterior falhou:\n{state['cypher_query']}\n"
            f"Erro retornado pelo Memgraph: {state['erro']}\n"
            "Corrija a consulta Cypher seguindo estritamente o schema."
        )
    else:
        prompt_usuario = f"Pergunta: {state['pergunta']}"

    mensagens.append(HumanMessage(content=prompt_usuario))
    resposta_llm = llm.invoke(mensagens)
    query_limpa = _limpar_cypher(resposta_llm.content)

    return {
        "cypher_query": query_limpa,
        "tentativas": state.get("tentativas", 0) + 1,
        "erro": None,
    }


def executar_cypher(state: GraphRAGState) -> dict:
    try:
        dados = db.executar_leitura(state["cypher_query"])
        return {"subgrafo": dados, "erro": None}
    except Exception as e:
        return {"subgrafo": [], "erro": str(e)}


def decidir_proximo_passo(state: GraphRAGState) -> str:
    if state.get("erro") and state.get("tentativas", 0) < 2:
        return "gerar_cypher"
    return "gerar_resposta"


def gerar_resposta(state: GraphRAGState) -> dict:
    if state.get("erro"):
        return {
            "resposta": (
                "Não foi possível consultar o grafo devido a um erro na geração da consulta Cypher. "
                f"Detalhe técnico: {state['erro']}"
            )
        }

    if not state.get("subgrafo"):
        return {
            "resposta": (
                "Não encontrei relações modeladas no grafo de conhecimento do RuneterraGraph "
                "para responder a essa pergunta. (Resposta bloqueada para evitar alucinação)."
            )
        }

    prompt_grounding = f"""
Você é o assistente analítico do RuneterraGraph (League of Legends).
Responda à pergunta do usuário utilizando EXCLUSIVAMENTE os dados do subgrafo extraído abaixo.

REGRAS ESTRITAS:
- NÃO utilize conhecimento externo sobre League of Legends que não esteja explícito nos dados abaixo.
- Cite explicitamente os campeões, habilidades, mecânicas e as relações do grafo (ex.: TEM_SINERGIA_COM, APLICA, TEM_VANTAGEM_SOBRE) que justificam a resposta.
- Seja direto e objetivo em português do Brasil.

Pergunta do usuário: {state['pergunta']}

Subgrafo extraído do Memgraph:
{state['subgrafo']}
"""
    resposta_final = llm.invoke([HumanMessage(content=prompt_grounding)])
    return {"resposta": _extrair_texto(resposta_final.content)}


def construir_grafo():
    builder = StateGraph(GraphRAGState)
    builder.add_node("gerar_cypher", gerar_cypher)
    builder.add_node("executar_cypher", executar_cypher)
    builder.add_node("gerar_resposta", gerar_resposta)

    builder.add_edge(START, "gerar_cypher")
    builder.add_edge("gerar_cypher", "executar_cypher")
    builder.add_conditional_edges(
        "executar_cypher",
        decidir_proximo_passo,
        {
            "gerar_cypher": "gerar_cypher",
            "gerar_resposta": "gerar_resposta",
        },
    )
    builder.add_edge("gerar_resposta", END)

    return builder.compile()


graphrag_app = construir_grafo()