import sys

from . import config
from .load_memgraph import conectar
from .transform import montar_grafo, sinergias_esperadas

LABELS = ["Campeao", "Habilidade", "Classe", "Rota", "TipoDano", "Mecanica"]
RELACOES = ["EXERCE", "JOGA_EM", "CAUSA", "TEM_HABILIDADE", "APLICA",
            "TEM_SINERGIA_COM", "TEM_VANTAGEM_SOBRE"]

CONSULTA_EXEMPLO = """
MATCH (jg:Campeao)-[:JOGA_EM]->(:Rota {nome: "Selva"}),
      (jg)-[:TEM_HABILIDADE]->(h:Habilidade)-[:APLICA]->(:Mecanica {nome: "Knock-up"}),
      (jg)-[s:TEM_SINERGIA_COM]->(mid:Campeao {nome: "Yasuo"})-[:JOGA_EM]->(:Rota {nome: "Meio"})
RETURN jg.nome AS Cacador, h.nome AS Habilidade, s.motivo AS Justificativa
ORDER BY Cacador
"""


def _um(session, query, **p):
    return session.run(query, **p).single()[0]


def validar(g: dict = None, driver=None) -> bool:
    g = g or montar_grafo()
    proprio = driver is None
    driver = driver or conectar()
    ok = True

    def checar(cond, msg):
        nonlocal ok
        print(("  OK    " if cond else "  FALHA ") + msg)
        ok = ok and cond

    try:
        with driver.session() as s:
            print("Contagens:")
            for label in LABELS:
                print(f"  {label:<12} {_um(s, f'MATCH (n:{label}) RETURN count(n)')}")
            for rel in RELACOES:
                print(f"  {rel:<20} {_um(s, f'MATCH ()-[r:{rel}]->() RETURN count(r)')}")

            print("Contrato:")
            fora = _um(s, "MATCH (n) WHERE size(labels(n)) = 0 OR NOT labels(n)[0] IN $l "
                          "RETURN count(n)", l=LABELS)
            checar(fora == 0, f"nenhum nó fora dos rótulos do schema ({fora})")
            n_camp = _um(s, "MATCH (c:Campeao) WHERE c.patch = $p RETURN count(c)", p=g["patch"])
            checar(n_camp == len(g["campeoes"]),
                   f"{len(g['campeoes'])} campeões no patch {g['patch']} ({n_camp})")
            sem_rota = _um(s, "MATCH (c:Campeao) WHERE NOT exists((c)-[:JOGA_EM]->()) RETURN count(c)")
            checar(sem_rota == 0, f"todo campeão tem rota ({sem_rota} sem)")
            sem_dono = _um(s, "MATCH (h:Habilidade) WHERE NOT exists((:Campeao)-[:TEM_HABILIDADE]->(h)) RETURN count(h)")
            checar(sem_dono == 0, f"toda habilidade tem campeão ({sem_dono} órfãs)")
            sem_desc = _um(s, "MATCH (h:Habilidade) WHERE h.descricao IS NULL OR h.descricao = '' "
                              "RETURN count(h)")
            checar(sem_desc == 0, f"toda habilidade tem descrição ({sem_desc} sem)")

            sem_atrib = _um(s, "MATCH (c:Campeao) WHERE c.vida_base IS NULL RETURN count(c)")
            checar(sem_atrib == 0, f"todo campeão tem atributos base ({sem_atrib} sem)")
            n_cur = _um(s, "MATCH ()-[s:TEM_SINERGIA_COM]->() WHERE s.origem = 'curadoria' RETURN count(s)")
            checar(n_cur == len(g["sinergias"]), f"{len(g['sinergias'])} sinergias curadas ({n_cur})")

            print("Inferência:")
            banco = {(r["a"], r["b"]) for r in s.run(
                "MATCH (a:Campeao)-[s:TEM_SINERGIA_COM]->(b:Campeao) "
                "WHERE s.origem = 'inferencia' RETURN a.nome AS a, b.nome AS b")}
            esperado = sinergias_esperadas(g)
            checar(banco == esperado, f"{len(esperado)} sinergias esperadas, {len(banco)} no banco")
            for a, b in sorted(esperado - banco):
                print(f"        faltando: {a} -> {b}")
            for a, b in sorted(banco - esperado):
                print(f"        sobrando: {a} -> {b}")

            print("Consulta exemplo da proposta (caçadores com Knock-up + Yasuo no meio):")
            for r in s.run(CONSULTA_EXEMPLO):
                print(f"  - {r['Cacador']} | {r['Habilidade']} | {r['Justificativa']}")
    finally:
        if proprio:
            driver.close()
    print("Tudo certo." if ok else "Há falhas acima.")
    return ok


if __name__ == "__main__":
    sys.exit(0 if validar() else 1)
