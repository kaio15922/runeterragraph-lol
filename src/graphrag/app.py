import streamlit as st
from pipeline import graphrag_app

st.set_page_config(page_title="RuneterraGraph", page_icon="⚔️", layout="centered")

st.title("⚔️ RuneterraGraph")
st.caption("Análise de Sinergias e Matchups (Selva & Meio) com Memgraph + GraphRAG")

exemplos = [
    "Quais caçadores aplicam knock-up e têm sinergia com Yasuo no meio?",
    "Contra quem o Yasuo tem vantagem e qual o motivo?",
    "Quais campeões jogam na Selva e qual tipo de dano eles causam?",
    "Qual a sinergia entre Jinx e Thresh?",  # Teste fora do domínio (anti-alucinação)
]

st.markdown("**Exemplos rápidos:**")
cols = st.columns(2)
for i, ex in enumerate(exemplos):
    if cols[i % 2].button(ex, use_container_width=True):
        st.session_state["pergunta_selecionada"] = ex

pergunta = st.chat_input("Pergunte sobre sinergias, habilidades ou matchups...")
if "pergunta_selecionada" in st.session_state:
    pergunta = st.session_state.pop("pergunta_selecionada")

if pergunta:
    with st.chat_message("user"):
        st.markdown(pergunta)

    with st.chat_message("assistant"):
        with st.spinner("Consultando grafo de conhecimento..."):
            resultado = graphrag_app.invoke({"pergunta": pergunta, "tentativas": 0})

        st.markdown(resultado["resposta"])

        with st.expander("Auditoria do GraphRAG (Cypher + Subgrafo)"):
            st.markdown("**Consulta Cypher gerada:**")
            st.code(resultado["cypher_query"], language="cypher")
            st.markdown("**Subgrafo retornado pelo Memgraph:**")
            st.json(resultado["subgrafo"])