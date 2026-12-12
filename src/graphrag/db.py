import os
import re
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()

PADRAO_EVITAR = re.compile(r"\b(CREATE|MERGE|DELETE|DETACH|SET|DROP|REMOVE)\b", re.IGNORECASE)

class MemgraphCliente:
    def __init__(self):
        uri = os.getenv("MEMGRAPH_URI", "bolt://localhost:7687")
        user = os.getenv("MEMGRAPH_USER", "")
        password = os.getenv("MEMGRAPH_PASSWORD", "")
        auth = (user, password) if user else None
        self.driver = GraphDatabase.driver(uri, auth=auth)

    def close(self):
        self.driver.close()

    def executar_leitura(self, cypher: str) -> list[dict]:
        if PADRAO_EVITAR.search(cypher):
            raise ValueError("Essa operação foi bloqueada. Apenas consultas de leitura e escrita (MATCH/WHERE e RETURN) são permitidas")

        with self.driver.session() as sessao:
            resultado = sessao.run(cypher)
            return [record.data for record in resultado]

    def obter_valores_dominio(self) -> dict:
        queries = {
            "rotas": "MATCH (r:Rota) RETURN DISTINCT r.nome AS nome",
            "classes": "MATCH (c:Classe) RETURN DISTINCT c.nome AS nome",
            "tipos_dano": "MATCH (t:TipoDano) RETURN DISTINCT t.nome AS nome",
            "mecanicas": "MATCH (m:Mecanica) RETURN DISTINCT m.nome AS nome",
        }
        dominio = {}
        with self.driver.session() as session:
            for chave, query in queries.items():
                dominio[chave] = [r["nome"] for r in session.run(query)]
        return dominio