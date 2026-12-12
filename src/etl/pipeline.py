"""Pipeline completo da Pessoa A: extrai -> transforma -> carrega -> valida.

Uso (na raiz do repositório, com o Memgraph rodando):
    python -m src.etl.pipeline --reset          # 1ª vez: substitui o mock pela base real
    python -m src.etl.pipeline                  # recargas (idempotente)
    python -m src.etl.pipeline --skip-extract   # usa só os JSONs já em data/raw
    python -m src.etl.pipeline --dry-run        # só valida a curadoria, não toca no banco
"""

import argparse
import sys

from . import config
from .extract_ddragon import extrair
from .load_memgraph import carregar
from .transform import ErroCuradoria, montar_grafo
from .validate import validar


def main():
    p = argparse.ArgumentParser(description="ETL RuneterraGraph")
    p.add_argument("--versao", default=config.DDRAGON_VERSION)
    p.add_argument("--lang", default=config.DDRAGON_LANG)
    p.add_argument("--reset", action="store_true", help="apaga o grafo atual (ex.: o mock) antes da carga")
    p.add_argument("--skip-extract", action="store_true", help="não acessa a Data Dragon")
    p.add_argument("--force-download", action="store_true", help="ignora o cache de data/raw")
    p.add_argument("--dry-run", action="store_true", help="não conecta no Memgraph")
    args = p.parse_args()

    if not args.skip_extract:
        print("[1/4] Extraindo da Data Dragon")
        extrair(args.versao, args.lang, args.force_download)

    print("[2/4] Montando o grafo (Data Dragon + curadoria)")
    try:
        g = montar_grafo(args.versao, args.lang)
    except ErroCuradoria as erro:
        print(f"Erro na curadoria:\n{erro}")
        sys.exit(1)
    print(f"  {len(g['campeoes'])} campeões, {len(g['habilidades'])} habilidades, "
          f"{len(g['aplica'])} mecânicas aplicadas, {len(g['vantagens'])} matchups")
    if args.dry_run:
        return

    print(f"[3/4] Carregando em {config.MEMGRAPH_URI}")
    carregar(g, reset=args.reset)

    print("[4/4] Validando")
    sys.exit(0 if validar(g) else 1)


if __name__ == "__main__":
    main()
