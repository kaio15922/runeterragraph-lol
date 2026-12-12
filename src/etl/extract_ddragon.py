"""Extração da Riot Data Dragon (API estática, patch fixado).

Baixa o JSON completo de cada campeão listado em data/curated/campeoes.csv
e salva em data/raw/<versao>_<lang>/<Id>.json. Arquivos já baixados são
reaproveitados (use --force para baixar de novo).

Uso:
    python -m src.etl.extract_ddragon [--versao 14.24.1] [--lang pt_BR] [--force]
"""

import argparse
import json
import time

import requests

from . import config
from .transform import ler_campeoes_curados

TIMEOUT = 20
TENTATIVAS = 3


def _get_json(url: str):
    ultimo_erro = None
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            resp = requests.get(url, timeout=TIMEOUT)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as erro:
            ultimo_erro = erro
            time.sleep(1.5 * tentativa)
    raise RuntimeError(f"Falha ao baixar {url}: {ultimo_erro}")


def resolver_versao(versao: str) -> str:
    """Aceita 'latest' ou uma versão explícita e confere se ela existe."""
    versoes = _get_json(f"{config.DDRAGON_BASE}/api/versions.json")
    if versao == "latest":
        return versoes[0]
    if versao not in versoes:
        raise ValueError(
            f"Versão '{versao}' não existe na Data Dragon. Exemplos válidos: {versoes[:5]}"
        )
    return versao


def extrair(versao: str = config.DDRAGON_VERSION, lang: str = config.DDRAGON_LANG,
            force: bool = False) -> list:
    versao = resolver_versao(versao)
    destino = config.dir_raw_versao(versao, lang)
    destino.mkdir(parents=True, exist_ok=True)
    base = f"{config.DDRAGON_BASE}/cdn/{versao}/data/{lang}"

    # Lista geral: valida que os ids da curadoria existem nesse patch
    resumo_path = destino / "champion.json"
    if force or not resumo_path.exists():
        resumo_path.write_text(
            json.dumps(_get_json(f"{base}/champion.json"), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    ids_validos = set(json.loads(resumo_path.read_text(encoding="utf-8"))["data"].keys())

    ids = [c["id"] for c in ler_campeoes_curados()]
    invalidos = [i for i in ids if i not in ids_validos]
    if invalidos:
        raise ValueError(f"Ids da curadoria inexistentes no patch {versao}: {invalidos}")

    salvos = []
    for champ_id in ids:
        arq = destino / f"{champ_id}.json"
        if force or not arq.exists():
            dados = _get_json(f"{base}/champion/{champ_id}.json")
            arq.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"  baixado  {champ_id}")
        else:
            print(f"  em cache {champ_id}")
        salvos.append(arq)
    print(f"{len(salvos)} campeões em {destino}")
    return salvos


def main():
    parser = argparse.ArgumentParser(description="Extrai campeões da Data Dragon")
    parser.add_argument("--versao", default=config.DDRAGON_VERSION)
    parser.add_argument("--lang", default=config.DDRAGON_LANG)
    parser.add_argument("--force", action="store_true", help="baixa de novo mesmo com cache")
    args = parser.parse_args()
    extrair(args.versao, args.lang, args.force)


if __name__ == "__main__":
    main()
