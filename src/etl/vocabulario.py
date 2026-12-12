"""Vocabulário fixo do grafo (contrato de escrita entre ETL e GraphRAG).

Qualquer texto que vire nó de domínio (Rota, Classe, TipoDano, Mecanica)
precisa estar aqui, escrito exatamente assim. A Pessoa B pode importar este
módulo para montar o prompt de Text-to-Cypher com os valores válidos.
"""

ROTAS = ["Selva", "Meio"]

# Tags da Data Dragon (inglês) -> nome do nó :Classe
CLASSES_DDRAGON = {
    "Fighter": "Lutador",
    "Assassin": "Assassino",
    "Tank": "Tanque",
    "Mage": "Mago",
    "Marksman": "Atirador",
    "Support": "Suporte",
}
CLASSES = list(CLASSES_DDRAGON.values())

TIPOS_DANO = ["Físico", "Mágico"]

# "Knock-up" cobre todo efeito que deixa o alvo no ar (arremesso para cima
# ou para trás), que é o que habilita o Último Suspiro (R) do Yasuo.
MECANICAS = [
    "Knock-up",
    "Atordoamento",
    "Escudo",
    "Enraizamento",
    "Provocação",
    "Supressão",
    "Medo",
    "Encanto",
]

# Ordem dos spells na Data Dragon + passiva
TECLAS = ["P", "Q", "W", "E", "R"]
TECLA_EXIBICAO = {"P": "Passiva", "Q": "Q", "W": "W", "E": "E", "R": "R"}
