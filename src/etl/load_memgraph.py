import re
from pathlib import Path

from neo4j import GraphDatabase
from neo4j.exceptions import Neo4jError

from . import config


def conectar():
    auth = (config.MEMGRAPH_USER, config.MEMGRAPH_PASSWORD) if config.MEMGRAPH_USER else None
    return GraphDatabase.driver(config.MEMGRAPH_URI, auth=auth)


def ler_statements(caminho: Path):
    linhas = [l for l in caminho.read_text(encoding="utf-8").splitlines()
              if not l.strip().startswith("//")]
    texto = "\n".join(linhas)
    return [s.strip() for s in re.split(r";\s*(?:\n|$)", texto) if s.strip()]


def _run(session, query, **params):
    return session.run(query, **params).consume()


def aplicar_schema(session):
    for stmt in ler_statements(config.DIR_CYPHER / "01_schema.cypher"):
        try:
            _run(session, stmt)
        except Neo4jError as erro:
            if "exist" in str(erro).lower():
                continue
            raise


def resetar(session):
    _run(session, "MATCH (n) DETACH DELETE n")


def carregar_dominios(session, g):
    for label, valores in (("Rota", g["rotas"]), ("Classe", g["classes"]),
                           ("TipoDano", g["tipos_dano"]), ("Mecanica", g["mecanicas"])):
        _run(session, f"UNWIND $valores AS v MERGE (:{label} {{nome: v}})", valores=valores)


def carregar_campeoes(session, g):
    rows = g["campeoes"]
    _run(session, """
        UNWIND $rows AS row
        MERGE (c:Campeao {nome: row.nome})
        SET c.id = row.id, c.titulo = row.titulo, c.recurso = row.recurso, c.patch = row.patch
        SET c += row.atributos
    """, rows=rows)

    _run(session, """
        UNWIND $rows AS row
        MATCH (c:Campeao {nome: row.nome})-[r:JOGA_EM|EXERCE|CAUSA]->()
        DELETE r
    """, rows=rows)
    _run(session, """
        UNWIND $rows AS row
        MATCH (c:Campeao {nome: row.nome})
        UNWIND row.rotas AS nome_rota
        MATCH (r:Rota {nome: nome_rota})
        MERGE (c)-[:JOGA_EM]->(r)
    """, rows=rows)
    _run(session, """
        UNWIND $rows AS row
        MATCH (c:Campeao {nome: row.nome})
        UNWIND row.classes AS nome_classe
        MATCH (cl:Classe {nome: nome_classe})
        MERGE (c)-[:EXERCE]->(cl)
    """, rows=rows)
    _run(session, """
        UNWIND $rows AS row
        MATCH (c:Campeao {nome: row.nome})
        UNWIND row.tipos_dano AS nome_dano
        MATCH (td:TipoDano {nome: nome_dano})
        MERGE (c)-[:CAUSA]->(td)
    """, rows=rows)


def carregar_habilidades(session, g):
    rows = g["habilidades"]
    _run(session, """
        UNWIND $rows AS row
        MATCH (c:Campeao {nome: row.campeao_nome})
        MERGE (h:Habilidade {id: row.id})
        SET h.nome = row.nome, h.tecla = row.tecla, h.descricao = row.descricao,
            h.exige_mecanica = row.exige_mecanica
        MERGE (c)-[:TEM_HABILIDADE]->(h)
    """, rows=rows)

    _run(session, """
        UNWIND $ids AS hid
        MATCH (:Habilidade {id: hid})-[a:APLICA]->()
        DELETE a
    """, ids=[h["id"] for h in rows])
    _run(session, """
        UNWIND $rows AS row
        MATCH (h:Habilidade {id: row.habilidade_id}), (m:Mecanica {nome: row.mecanica})
        MERGE (h)-[:APLICA]->(m)
    """, rows=g["aplica"])


def carregar_vantagens(session, g):
    _run(session, """
        MATCH ()-[v:TEM_VANTAGEM_SOBRE]->()
        WHERE v.origem = "curadoria"
        DELETE v
    """)
    _run(session, """
        UNWIND $rows AS row
        MATCH (a:Campeao {nome: row.campeao}), (b:Campeao {nome: row.oponente})
        MERGE (a)-[v:TEM_VANTAGEM_SOBRE]->(b)
        SET v.motivo = row.motivo, v.origem = "curadoria"
    """, rows=g["vantagens"])


def carregar_sinergias_curadas(session, g):
    _run(session, """
        MATCH ()-[s:TEM_SINERGIA_COM]->()
        WHERE s.origem = "curadoria"
        DELETE s
    """)
    _run(session, """
        UNWIND $rows AS row
        MATCH (a:Campeao {nome: row.campeao}), (b:Campeao {nome: row.aliado})
        MERGE (a)-[s:TEM_SINERGIA_COM]->(b)
        SET s.motivo = row.motivo, s.origem = "curadoria"
    """, rows=g["sinergias"])


def rodar_inferencia(session):
    for stmt in ler_statements(config.DIR_CYPHER / "03_inferencia.cypher"):
        _run(session, stmt)


def carregar(g: dict, reset: bool = False, driver=None):
    proprio = driver is None
    driver = driver or conectar()
    try:
        with driver.session() as session:
            if reset:
                print("  apagando o grafo atual (--reset)")
                resetar(session)
            aplicar_schema(session)
            carregar_dominios(session, g)
            carregar_campeoes(session, g)
            carregar_habilidades(session, g)
            carregar_vantagens(session, g)
            # curadas antes da inferência, para a regra não sobrescrever
            carregar_sinergias_curadas(session, g)
            rodar_inferencia(session)
    finally:
        if proprio:
            driver.close()
