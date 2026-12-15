import json
import shutil

import pytest

from src.etl import config
from src.etl.load_memgraph import carregar, ler_statements
from src.etl.transform import (ErroCuradoria, limpar_texto, ler_campeoes_curados,
                               montar_grafo, sinergias_esperadas)

NOMES = {"LeeSin": "Lee Sin", "JarvanIV": "Jarvan IV", "XinZhao": "Xin Zhao",
         "TwistedFate": "Twisted Fate", "Nunu": "Nunu e Willump"}
TAGS = {"Malphite": ["Tank", "Fighter"], "Yasuo": ["Fighter", "Assassin"],
        "Syndra": ["Mage"], "LeeSin": ["Fighter", "Assassin"]}


def _fake_ddragon(champ_id):
    nome = NOMES.get(champ_id, champ_id)
    spell = lambda t: {"id": f"{champ_id}{t}", "name": f"{nome} {t}",
                       "description": f"Habilidade <status>{t}</status><br>de {nome}."}
    return {"type": "champion", "version": "14.24.1", "data": {champ_id: {
        "id": champ_id, "key": "1", "name": nome, "title": f"o título de {nome}",
        "tags": TAGS.get(champ_id, ["Fighter"]), "partype": "Mana",
        "info": {"attack": 5, "defense": 5, "magic": 5, "difficulty": 6},
        "stats": {"hp": 600, "armor": 30, "spellblock": 32, "attackdamage": 60,
                  "attackspeed": 0.65, "movespeed": 345, "attackrange": 125},
        "passive": {"name": f"{nome} P", "description": "Passiva &amp; texto"},
        "spells": [spell(t) for t in "QWER"],
    }}}


@pytest.fixture
def raw(tmp_path):
    for c in ler_campeoes_curados():
        (tmp_path / f"{c['id']}.json").write_text(json.dumps(_fake_ddragon(c["id"])), encoding="utf-8")
    return tmp_path


@pytest.fixture
def grafo(raw):
    return montar_grafo(dir_raw=raw)


def test_tamanho_do_escopo(grafo):
    assert 20 <= len(grafo["campeoes"]) <= 30
    assert len(grafo["habilidades"]) == 5 * len(grafo["campeoes"])
    assert grafo["patch"] == "14.24"


def test_campeao_segue_contrato(grafo):
    lee = next(c for c in grafo["campeoes"] if c["id"] == "LeeSin")
    assert set(lee) >= {"id", "nome", "titulo", "recurso", "patch"}
    assert lee["nome"] == "Lee Sin" and lee["rotas"] == ["Selva"]
    assert lee["classes"] == ["Lutador", "Assassino"]
    assert lee["tipos_dano"] == ["Físico"]
    assert lee["atributos"]["vida_base"] == 600 and lee["atributos"]["dificuldade"] == 6


def test_habilidades_ids_e_exigencia(grafo):
    hab = {h["id"]: h for h in grafo["habilidades"]}
    assert hab["Yasuo_R"]["exige_mecanica"] == "Knock-up"
    assert hab["Yasuo_P"]["tecla"] == "Passiva"
    assert hab["LeeSin_R"]["exige_mecanica"] is None
    assert "<" not in hab["Yasuo_Q"]["descricao"]
    assert {"habilidade_id": "LeeSin_R", "mecanica": "Knock-up"} in grafo["aplica"]


def test_limpar_texto():
    assert limpar_texto("A<br><br>B <status>C</status> &amp; D") == "A B C & D"


def test_sinergias_inferidas(grafo):
    pares = sinergias_esperadas(grafo)
    fontes = {a for a, b in pares}
    assert all(b == "Yasuo" for a, b in pares)
    assert {"Lee Sin", "Jarvan IV", "Sejuani", "Vi", "Zac", "Xin Zhao", "Gragas"} <= fontes
    assert not fontes & {"Yone", "Orianna", "Galio", "Taliyah", "Malphite"}
    assert "Syndra" not in fontes and "Amumu" not in fontes


def test_matchups_e_sinergias_curadas_por_nome(grafo):
    assert ("Yasuo", "Syndra") in {(v["campeao"], v["oponente"]) for v in grafo["vantagens"]}
    assert ("Jarvan IV", "Orianna") in {(s["campeao"], s["aliado"]) for s in grafo["sinergias"]}


def test_inferencia_respeita_curadoria(grafo):
    grafo["sinergias"].append({"campeao": "Lee Sin", "aliado": "Yasuo", "motivo": "manual"})
    assert ("Lee Sin", "Yasuo") not in sinergias_esperadas(grafo)


def test_curadoria_invalida_falha(raw, tmp_path_factory):
    cur = tmp_path_factory.mktemp("curated")
    for f in config.DIR_CURATED.glob("*.csv"):
        shutil.copy(f, cur)
    with open(cur / "habilidades_mecanicas.csv", "a", encoding="utf-8") as f:
        f.write("Yasuo,Q,Knockup,,grafia errada\n")
    with pytest.raises(ErroCuradoria, match="Knockup"):
        montar_grafo(dir_raw=raw, dir_curated=cur)


def test_arquivos_cypher_dividem_certo():
    schema = ler_statements(config.DIR_CYPHER / "01_schema.cypher")
    inf = ler_statements(config.DIR_CYPHER / "03_inferencia.cypher")
    assert len(schema) == 9 and len(inf) == 2
    assert all(not s.endswith(";") for s in schema + inf)


class _FakeSession:
    def __init__(self, log): self.log = log
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def run(self, query, **params):
        self.log.append((query, params))
        return self
    def consume(self): return None


class _FakeDriver:
    def __init__(self): self.log = []
    def session(self): return _FakeSession(self.log)


def test_carga_usa_merge_e_parametros(grafo):
    d = _FakeDriver()
    carregar(grafo, reset=True, driver=d)
    queries = [q for q, _ in d.log]
    assert queries[0].startswith("MATCH (n) DETACH DELETE")
    assert not any("CREATE (" in q for q in queries)
    camp = next(p for q, p in d.log if "MERGE (c:Campeao" in q)
    assert len(camp["rows"]) == len(grafo["campeoes"])
    assert any("TEM_SINERGIA_COM" in q and "MERGE" in q for q in queries)
    i_cur = next(i for i, q in enumerate(queries) if 'origem = "curadoria"' in q and "SINERGIA" in q)
    i_inf = next(i for i, q in enumerate(queries) if 'origem = "inferencia"' in q and "DELETE" in q)
    assert i_cur < i_inf
