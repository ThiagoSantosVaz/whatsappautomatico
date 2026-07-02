# -*- coding: utf-8 -*-
"""Controle de acesso do app (assinatura).

No Streamlit Community Cloud o app NÃO recebe webhook nem tem banco de dados.
Então a divisão é:

- Este módulo faz o LOGIN: confere o e-mail informado contra a lista de
  assinantes ativos.
- Quem RECEBE o webhook do Hotmart/Kiwify (compra aprovada, cancelamento,
  reembolso) e mantém a lista atualizada é uma automação externa
  (Make / Zapier / Google Apps Script) que escreve numa Planilha Google.
  Veja o passo a passo no README.

Fontes da lista de assinantes (em ordem de prioridade):
1. Planilha Google publicada em CSV  ->  st.secrets["assinantes_csv_url"]
   (a automação adiciona/remove linhas; o app relê a cada 5 min)
2. Lista fixa nos segredos            ->  st.secrets["assinantes"] = ["a@x.com", ...]

Segurança: este é um gate por e-mail (leve). Para verificação forte da
identidade, dá para evoluir para login Google via st.login() (Streamlit >= 1.42).
"""

from __future__ import annotations

import streamlit as st

LINK_ASSINATURA = "https://kiwify.com.br"  # troque pelo link do seu produto


def _secret(chave: str, padrao):
    """Lê um segredo sem quebrar quando não há secrets.toml configurado."""
    try:
        return st.secrets[chave]
    except Exception:
        return padrao


@st.cache_data(ttl=300, show_spinner=False)
def _assinantes_do_csv(url: str) -> set[str]:
    import pandas as pd
    df = pd.read_csv(url)
    col = next((c for c in df.columns if str(c).strip().lower() == "email"), df.columns[0])
    return {str(e).strip().lower() for e in df[col].dropna()}


def _assinantes_ativos() -> set[str]:
    url = _secret("assinantes_csv_url", "")
    if url:
        try:
            return _assinantes_do_csv(url)
        except Exception as e:  # planilha fora do ar não deve derrubar o app
            st.warning(f"Não consegui ler a lista de assinantes agora: {e}")
    return {str(e).strip().lower() for e in _secret("assinantes", [])}


def require_access() -> str:
    """Bloqueia o app até o usuário informar um e-mail de assinante ativo.
    Retorna o e-mail autenticado. Chame logo após st.set_page_config()."""
    if st.session_state.get("assinante_email"):
        return st.session_state["assinante_email"]

    st.title("💰 Planejamento Financeiro Familiar")
    st.markdown("Acesso exclusivo para **assinantes**.")
    with st.form("acesso"):
        email = st.text_input("E-mail usado na compra (Hotmart/Kiwify)")
        entrar = st.form_submit_button("Entrar")
    if entrar:
        email_norm = email.strip().lower()
        if email_norm and email_norm in _assinantes_ativos():
            st.session_state["assinante_email"] = email_norm
            st.rerun()
        else:
            st.error("E-mail não encontrado entre as assinaturas ativas. "
                     "Use o mesmo e-mail da compra.")
    st.info(f"Ainda não é assinante? [Assine aqui]({LINK_ASSINATURA}) para liberar o acesso.")
    st.stop()


def botao_sair() -> None:
    """Mostra o usuário conectado e um botão de sair na barra lateral."""
    email = st.session_state.get("assinante_email")
    if not email:
        return
    with st.sidebar:
        st.caption(f"👤 {email}")
        if st.button("Sair", use_container_width=True):
            st.session_state.pop("assinante_email", None)
            st.rerun()
