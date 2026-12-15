import csv
import html
import json
import re
from pathlib import Path

from . import config
from .vocabulario import (CLASSES_DDRAGON, MECANICAS, ROTAS, TECLA_EXIBICAO,
                          TECLAS, TIPOS_DANO)


class ErroCuradoria(ValueError):
    pass


def _ler_csv(nome: str, dir_curated: Path = None):
    caminho = (dir_curated or config.DIR_CURATED) / nome
    with open(caminho, encoding="utf-8", newline="") as f:
        return [{k: (v or "").strip() for k, v in linha.items()} for linha in csv.DictReader(f)]


def _lista(valor: str):
    return [v.strip() for v in valor.split("|") if v.strip()]


def ler_campeoes_curados(dir_curated: Path = None):
    linhas = _ler_csv("campeoes.csv", dir_curated)
    erros, vistos = [], set()
    for i, l in enumerate(linhas, start=2):
        if l["id"] in vistos:
            erros.append(f"campeoes.csv:{i} id duplicado '{l['id']}'")
        vistos.add(l["id"])
        l["rotas"] = _lista(l["rotas"])
        l["tipo_dano"] = _lista(l["tipo_dano"])
        for r in l["rotas"]:
            if r not in ROTAS:
                erros.append(f"campeoes.csv:{i} rota inválida '{r}' (válidas: {ROTAS})")
        for t in l["tipo_dano"]:
            if t not in TIPOS_DANO:
                erros.append(f"campeoes.csv:{i} tipo de dano inválido '{t}' (válidos: {TIPOS_DANO})")
        if not l["rotas"] or not l["tipo_dano"]:
            erros.append(f"campeoes.csv:{i} rotas e tipo_dano são obrigatórios")
    if erros:
        raise ErroCuradoria("\n".join(erros))
    return linhas


def ler_habilidades_curadas(ids_campeoes, dir_curated: Path = None):
    linhas = _ler_csv("habilidades_mecanicas.csv", dir_curated)
    erros = []
    for i, l in enumerate(linhas, start=2):
        if l["campeao_id"] not in ids_campeoes:
            erros.append(f"habilidades_mecanicas.csv:{i} campeão '{l['campeao_id']}' não está em campeoes.csv")
        if l["tecla"] not in TECLAS:
            erros.append(f"habilidades_mecanicas.csv:{i} tecla inválida '{l['tecla']}' (válidas: {TECLAS})")
        for campo in ("aplica", "exige"):
            if l[campo] and l[campo] not in MECANICAS:
                erros.append(f"habilidades_mecanicas.csv:{i} {campo} '{l[campo]}' fora do vocabulário {MECANICAS}")
        if not l["aplica"] and not l["exige"]:
            erros.append(f"habilidades_mecanicas.csv:{i} linha sem 'aplica' nem 'exige'")
    if erros:
        raise ErroCuradoria("\n".join(erros))
    return linhas


def ler_matchups_curados(ids_campeoes, dir_curated: Path = None):
    linhas = _ler_csv("matchups.csv", dir_curated)
    erros = []
    for i, l in enumerate(linhas, start=2):
        for campo in ("campeao_id", "oponente_id"):
            if l[campo] not in ids_campeoes:
                erros.append(f"matchups.csv:{i} {campo} '{l[campo]}' não está em campeoes.csv")
        if l["campeao_id"] == l["oponente_id"]:
            erros.append(f"matchups.csv:{i} campeão contra ele mesmo")
        if not l["motivo"]:
            erros.append(f"matchups.csv:{i} motivo obrigatório")
    if erros:
        raise ErroCuradoria("\n".join(erros))
    return linhas


_TAG_HTML = re.compile(r"<[^>]+>")


def limpar_texto(texto: str) -> str:
    texto = re.sub(r"<br\s*/?>", " ", texto or "", flags=re.I)
    texto = html.unescape(_TAG_HTML.sub("", texto))
    return re.sub(r"\s+", " ", texto).strip()


def ler_campeao_ddragon(champ_id: str, dir_raw: Path) -> dict:
    caminho = dir_raw / f"{champ_id}.json"
    if not caminho.exists():
        raise FileNotFoundError(
            f"{caminho} não encontrado. Rode antes: python -m src.etl.extract_ddragon"
        )
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return dados["data"][champ_id]


ATRIBUTOS_BASE = {
    "vida_base": ("stats", "hp"),
    "armadura_base": ("stats", "armor"),
    "resistencia_magica_base": ("stats", "spellblock"),
    "dano_ataque_base": ("stats", "attackdamage"),
    "velocidade_ataque_base": ("stats", "attackspeed"),
    "velocidade_movimento": ("stats", "movespeed"),
    "alcance_ataque": ("stats", "attackrange"),
    "dificuldade": ("info", "difficulty"),
}


def extrair_atributos(dd: dict) -> dict:
    return {prop: dd.get(grupo, {}).get(chave) for prop, (grupo, chave) in ATRIBUTOS_BASE.items()}


def ler_sinergias_curadas(ids_campeoes, dir_curated: Path = None):
    linhas = _ler_csv("sinergias.csv", dir_curated)
    erros, pares = [], set()
    for i, l in enumerate(linhas, start=2):
        for campo in ("campeao_id", "aliado_id"):
            if l[campo] not in ids_campeoes:
                erros.append(f"sinergias.csv:{i} {campo} '{l[campo]}' não está em campeoes.csv")
        if l["campeao_id"] == l["aliado_id"]:
            erros.append(f"sinergias.csv:{i} campeão com ele mesmo")
        if (l["campeao_id"], l["aliado_id"]) in pares:
            erros.append(f"sinergias.csv:{i} par duplicado")
        pares.add((l["campeao_id"], l["aliado_id"]))
        if not l["motivo"]:
            erros.append(f"sinergias.csv:{i} motivo obrigatório")
    if erros:
        raise ErroCuradoria("\n".join(erros))
    return linhas


def montar_grafo(versao: str = config.DDRAGON_VERSION, lang: str = config.DDRAGON_LANG,
                 dir_raw: Path = None, dir_curated: Path = None) -> dict:
    dir_raw = dir_raw or config.dir_raw_versao(versao, lang)
    patch = config.patch_curto(versao)

    curados = ler_campeoes_curados(dir_curated)
    ids = {c["id"] for c in curados}
    hab_curadas = ler_habilidades_curadas(ids, dir_curated)
    matchups = ler_matchups_curados(ids, dir_curated)
    sinergias = ler_sinergias_curadas(ids, dir_curated)

    campeoes, habilidades, aplica = [], [], []
    nome_por_id = {}

    for cur in curados:
        dd = ler_campeao_ddragon(cur["id"], dir_raw)
        classes = []
        for tag in dd.get("tags", []):
            if tag not in CLASSES_DDRAGON:
                raise ErroCuradoria(f"Tag '{tag}' de {cur['id']} sem mapeamento em CLASSES_DDRAGON")
            classes.append(CLASSES_DDRAGON[tag])

        nome_por_id[cur["id"]] = dd["name"]
        campeoes.append({
            "id": dd["id"],
            "nome": dd["name"],
            "titulo": dd["title"],
            "recurso": dd.get("partype") or "Nenhum",
            "patch": patch,
            "atributos": extrair_atributos(dd),
            "rotas": cur["rotas"],
            "classes": classes,
            "tipos_dano": cur["tipo_dano"],
        })

        spells = dd.get("spells", [])
        if len(spells) != 4:
            raise ErroCuradoria(f"{cur['id']} tem {len(spells)} spells na Data Dragon (esperado 4)")
        fontes = [("P", dd["passive"])] + list(zip(["Q", "W", "E", "R"], spells))
        for tecla, s in fontes:
            habilidades.append({
                "id": f"{dd['id']}_{tecla}",
                "campeao_nome": dd["name"],
                "nome": s["name"],
                "tecla": TECLA_EXIBICAO[tecla],
                "descricao": limpar_texto(s.get("description", "")),
                "exige_mecanica": None,
            })

    hab_por_id = {h["id"]: h for h in habilidades}
    for l in hab_curadas:
        hab_id = f"{l['campeao_id']}_{l['tecla']}"
        if l["aplica"]:
            aplica.append({"habilidade_id": hab_id, "mecanica": l["aplica"]})
        if l["exige"]:
            atual = hab_por_id[hab_id]["exige_mecanica"]
            if atual and atual != l["exige"]:
                raise ErroCuradoria(f"{hab_id} exige duas mecânicas diferentes ({atual}, {l['exige']})")
            hab_por_id[hab_id]["exige_mecanica"] = l["exige"]

    vantagens = [{
        "campeao": nome_por_id[m["campeao_id"]],
        "oponente": nome_por_id[m["oponente_id"]],
        "motivo": m["motivo"],
    } for m in matchups]

    sinergias_curadas = [{
        "campeao": nome_por_id[s["campeao_id"]],
        "aliado": nome_por_id[s["aliado_id"]],
        "motivo": s["motivo"],
    } for s in sinergias]

    return {
        "patch": patch,
        "rotas": ROTAS,
        "classes": sorted({c for ch in campeoes for c in ch["classes"]}),
        "tipos_dano": TIPOS_DANO,
        "mecanicas": MECANICAS,
        "campeoes": campeoes,
        "habilidades": habilidades,
        "aplica": aplica,
        "vantagens": vantagens,
        "sinergias": sinergias_curadas,
    }


# Mesma regra de cypher/03_inferencia.cypher, usada para validar a carga
def sinergias_esperadas(grafo: dict) -> set:
    rotas = {c["nome"]: set(c["rotas"]) for c in grafo["campeoes"]}
    dono = {h["id"]: h["campeao_nome"] for h in grafo["habilidades"]}
    aplica_por_campeao = {}
    for a in grafo["aplica"]:
        aplica_por_campeao.setdefault(dono[a["habilidade_id"]], set()).add(a["mecanica"])
    pares = set()
    for h in grafo["habilidades"]:
        exige = h["exige_mecanica"]
        if not exige:
            continue
        aliado = h["campeao_nome"]
        for fonte, mecs in aplica_por_campeao.items():
            if fonte == aliado or exige not in mecs:
                continue
            if any(r1 != r2 for r1 in rotas[fonte] for r2 in rotas[aliado]):
                pares.add((fonte, aliado))
    curadas = {(s["campeao"], s["aliado"]) for s in grafo.get("sinergias", [])}
    return pares - curadas
