"""Configuração da ETL lida do .env (com valores padrão seguros)."""

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[2]
load_dotenv(RAIZ / ".env")

# Patch fixado para o projeto ser reprodutível (o mock usa "14.24").
DDRAGON_VERSION = os.getenv("DDRAGON_VERSION", "14.24.1")
DDRAGON_LANG = os.getenv("DDRAGON_LANG", "pt_BR")
DDRAGON_BASE = "https://ddragon.leagueoflegends.com"

MEMGRAPH_URI = os.getenv("MEMGRAPH_URI", "bolt://localhost:7687")
MEMGRAPH_USER = os.getenv("MEMGRAPH_USER", "")
MEMGRAPH_PASSWORD = os.getenv("MEMGRAPH_PASSWORD", "")

DIR_RAW = RAIZ / "data" / "raw"
DIR_CURATED = RAIZ / "data" / "curated"
DIR_CYPHER = RAIZ / "cypher"


def patch_curto(versao: str) -> str:
    """'14.24.1' -> '14.24' (formato usado na propriedade Campeao.patch)."""
    return ".".join(versao.split(".")[:2])


def dir_raw_versao(versao: str, lang: str) -> Path:
    return DIR_RAW / f"{versao}_{lang}"
