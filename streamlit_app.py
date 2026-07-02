# -*- coding: utf-8 -*-
"""
App web de Planejamento Financeiro Familiar.

Mesmo fluxo da planilha (Orçamento → Investimentos → Objetivos → Aposentadoria),
de forma interativa: o usuário edita as tabelas e os resultados recalculam na hora.
A aposentadoria é o objetivo principal — mostra o montante necessário a partir da
renda e o aporte mensal para chegar lá.

Rodar localmente:  streamlit run streamlit_app.py
"""

from io import BytesIO

import altair as alt
import pandas as pd
import streamlit as st

import auth
import financeiro as fin

# ----------------------------------------------------------------- config ---
st.set_page_config(page_title="Planejamento Financeiro", page_icon="💰", layout="wide")

# Controle de acesso (assinatura). Bloqueia tudo abaixo até o login.
auth.require_access()
auth.botao_sair()

MOEDA = st.column_config.NumberColumn(format="R$ %.2f")


def brl(valor: float) -> str:
    """Formata em Real com separadores brasileiros (1.234,56)."""
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def brl_md(valor: float) -> str:
    """Como brl(), mas escapa o '$' para uso em markdown (evita virar LaTeX)."""
    return brl(valor).replace("$", "\\$")


# ------------------------------------------------------- dados de exemplo ---
RENDAS_PADRAO = pd.DataFrame([
    {"Fonte": "Salário principal", "Quem": "Pessoa 1", "Valor": 7500.0},
    {"Fonte": "Salário do cônjuge", "Quem": "Pessoa 2", "Valor": 4000.0},
    {"Fonte": "Renda extra / freelance", "Quem": "Pessoa 1", "Valor": 500.0},
])

DESPESAS_PADRAO = pd.DataFrame([
    {"Categoria": "Moradia", "Item": "Aluguel / financiamento", "Tipo": "Necessidade", "Valor": 1800.0},
    {"Categoria": "Moradia", "Item": "Condomínio", "Tipo": "Necessidade", "Valor": 400.0},
    {"Categoria": "Moradia", "Item": "Energia / água / internet", "Tipo": "Necessidade", "Valor": 500.0},
    {"Categoria": "Alimentação", "Item": "Supermercado", "Tipo": "Necessidade", "Valor": 1200.0},
    {"Categoria": "Alimentação", "Item": "Restaurantes / delivery", "Tipo": "Desejo", "Valor": 400.0},
    {"Categoria": "Transporte", "Item": "Combustível / seguro / apps", "Tipo": "Necessidade", "Valor": 700.0},
    {"Categoria": "Saúde", "Item": "Plano de saúde + farmácia", "Tipo": "Necessidade", "Valor": 750.0},
    {"Categoria": "Educação", "Item": "Escola / cursos", "Tipo": "Necessidade", "Valor": 600.0},
    {"Categoria": "Lazer", "Item": "Assinaturas / passeios", "Tipo": "Desejo", "Valor": 380.0},
    {"Categoria": "Dívidas", "Item": "Cartão / empréstimos", "Tipo": "Necessidade", "Valor": 300.0},
    {"Categoria": "Outros", "Item": "Vestuário / imprevistos", "Tipo": "Desejo", "Valor": 350.0},
])

INVEST_PADRAO = pd.DataFrame([
    {"Ativo": "Tesouro Selic", "Classe": "Renda Fixa", "Valor": 12000.0, "Objetivo": "Reserva de emergência"},
    {"Ativo": "CDB liquidez diária", "Classe": "Renda Fixa", "Valor": 5000.0, "Objetivo": "Reserva de emergência"},
    {"Ativo": "Tesouro IPCA+ 2045", "Classe": "Renda Fixa", "Valor": 20000.0, "Objetivo": "Aposentadoria"},
    {"Ativo": "ETF Ibovespa", "Classe": "Ações", "Valor": 10000.0, "Objetivo": "Aposentadoria"},
    {"Ativo": "ETF S&P 500", "Classe": "Exterior", "Valor": 8000.0, "Objetivo": "Aposentadoria"},
    {"Ativo": "Fundos imobiliários", "Classe": "FIIs", "Valor": 6000.0, "Objetivo": "Aposentadoria"},
    {"Ativo": "Previdência (PGBL/VGBL)", "Classe": "Previdência", "Valor": 15000.0, "Objetivo": "Aposentadoria"},
    {"Ativo": "Poupança", "Classe": "Caixa", "Valor": 2000.0, "Objetivo": "Entrada da casa"},
])

OBJETIVOS_PADRAO = pd.DataFrame([
    {"Objetivo": "Entrada da casa", "Prioridade": "Alta", "Valor alvo": 80000.0, "Prazo (anos)": 10.0},
    {"Objetivo": "Trocar de carro", "Prioridade": "Média", "Valor alvo": 40000.0, "Prazo (anos)": 8.0},
    {"Objetivo": "Viagem em família", "Prioridade": "Média", "Valor alvo": 15000.0, "Prazo (anos)": 3.0},
    {"Objetivo": "Educação dos filhos", "Prioridade": "Alta", "Valor alvo": 100000.0, "Prazo (anos)": 15.0},
])

CLASSES = ["Renda Fixa", "Ações", "FIIs", "Exterior", "Previdência", "Caixa"]


# --------------------------------------------------- premissas (sidebar) ---
st.sidebar.title("⚙️ Premissas ajustáveis")
st.sidebar.caption("Mude aqui e o plano inteiro recalcula. As taxas são reais (acima da inflação).")

inflacao = st.sidebar.slider("Inflação de referência (a.a.)", 0.0, 0.15, 0.045, 0.005, format="%.3f")
rentab = st.sidebar.slider("Rentabilidade real (a.a.)", 0.0, 0.12, 0.05, 0.005, format="%.3f")
taxa_retirada = st.sidebar.slider("Taxa de retirada segura (a.a.)", 0.02, 0.07, 0.04, 0.005, format="%.3f")
st.sidebar.divider()
idade_atual = st.sidebar.number_input("Idade atual", 18, 80, 30)
idade_apos = st.sidebar.number_input("Idade para se aposentar", int(idade_atual) + 1, 90, 65)
perc_renda = st.sidebar.slider("% da renda desejada na aposentadoria", 0.3, 1.2, 0.80, 0.05)


# ------------------------------------------------------------- cabeçalho ---
st.title("💰 Planejamento Financeiro Familiar")
st.caption("Orçamento • Investimentos • Objetivos de Vida • Aposentadoria — a partir da sua renda.")

abas = st.tabs([
    "🏠 Início", "📊 Orçamento", "📈 Investimentos", "🎯 Objetivos", "🌴 Aposentadoria", "⬇️ Exportar",
])


# =============================================================== Orçamento ==
with abas[1]:
    st.subheader("Orçamento familiar mensal")
    col_r, col_d = st.columns(2)
    with col_r:
        st.markdown("**Rendas**")
        rendas = st.data_editor(
            RENDAS_PADRAO, num_rows="dynamic", use_container_width=True,
            column_config={"Valor": MOEDA}, key="rendas")
    with col_d:
        st.markdown("**Despesas**")
        despesas = st.data_editor(
            DESPESAS_PADRAO, num_rows="dynamic", use_container_width=True,
            column_config={
                "Valor": MOEDA,
                "Tipo": st.column_config.SelectboxColumn(options=["Necessidade", "Desejo"]),
            }, key="despesas")

renda_total = float(pd.to_numeric(rendas["Valor"], errors="coerce").fillna(0).sum())
despesas_total = float(pd.to_numeric(despesas["Valor"], errors="coerce").fillna(0).sum())
saldo_mensal = renda_total - despesas_total
taxa_poupanca = saldo_mensal / renda_total if renda_total else 0.0

necessidades = float(pd.to_numeric(
    despesas.loc[despesas["Tipo"] == "Necessidade", "Valor"], errors="coerce").fillna(0).sum())
desejos = float(pd.to_numeric(
    despesas.loc[despesas["Tipo"] == "Desejo", "Valor"], errors="coerce").fillna(0).sum())

with abas[1]:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Renda mensal", brl(renda_total))
    c2.metric("Despesas", brl(despesas_total))
    c3.metric("Saldo mensal", brl(saldo_mensal))
    c4.metric("Taxa de poupança", f"{taxa_poupanca:.0%}")

    st.markdown("**Regra 50/30/20** (referência de equilíbrio)")
    df_5030 = pd.DataFrame({
        "Grupo": ["Necessidades (≤50%)", "Desejos (≤30%)", "Poupança (≥20%)"],
        "Seu valor": [necessidades, desejos, max(0.0, saldo_mensal)],
        "Referência": [0.5 * renda_total, 0.3 * renda_total, 0.2 * renda_total],
    })
    df_5030["Situação"] = [
        "✅ OK" if necessidades <= 0.5 * renda_total else "⚠️ Acima",
        "✅ OK" if desejos <= 0.3 * renda_total else "⚠️ Acima",
        "✅ OK" if saldo_mensal >= 0.2 * renda_total else "⚠️ Abaixo",
    ]
    st.dataframe(df_5030, use_container_width=True, hide_index=True,
                 column_config={"Seu valor": MOEDA, "Referência": MOEDA})


# ============================================================ Investimentos ==
with abas[2]:
    st.subheader("Carteira de investimentos")
    objetivos_disponiveis = ["Reserva de emergência", "Aposentadoria"] + \
        OBJETIVOS_PADRAO["Objetivo"].tolist()
    investimentos = st.data_editor(
        INVEST_PADRAO, num_rows="dynamic", use_container_width=True,
        column_config={
            "Valor": MOEDA,
            "Classe": st.column_config.SelectboxColumn(options=CLASSES),
        }, key="investimentos")

patrimonio_total = float(pd.to_numeric(investimentos["Valor"], errors="coerce").fillna(0).sum())
inv = investimentos.copy()
inv["Valor"] = pd.to_numeric(inv["Valor"], errors="coerce").fillna(0)
patrimonio_apos = float(inv.loc[inv["Objetivo"] == "Aposentadoria", "Valor"].sum())
reserva_atual = float(inv.loc[inv["Objetivo"] == "Reserva de emergência", "Valor"].sum())
reserva_alvo = 6 * despesas_total

with abas[2]:
    c1, c2, c3 = st.columns(3)
    c1.metric("Patrimônio total", brl(patrimonio_total))
    c2.metric("Destinado à aposentadoria", brl(patrimonio_apos))
    c3.metric("Reserva de emergência",
              f"{(reserva_atual / reserva_alvo if reserva_alvo else 0):.0%} da meta",
              help=f"Meta: {brl_md(reserva_alvo)} (6× despesas) · Atual: {brl_md(reserva_atual)}")

    aloc = inv.groupby("Classe", as_index=False)["Valor"].sum()
    if patrimonio_total > 0 and not aloc.empty:
        pizza = alt.Chart(aloc).mark_arc(innerRadius=60).encode(
            theta="Valor:Q", color=alt.Color("Classe:N", title="Classe"),
            tooltip=["Classe", alt.Tooltip("Valor:Q", format=",.2f")],
        ).properties(height=280, title="Alocação por classe")
        st.altair_chart(pizza, use_container_width=True)


# ============================================================== Objetivos ==
with abas[3]:
    st.subheader("Objetivos de vida")
    st.caption("O aporte mensal é calculado com a rentabilidade real das premissas. "
               "O 'já acumulado' vem dos investimentos vinculados a cada objetivo.")
    objetivos = st.data_editor(
        OBJETIVOS_PADRAO, num_rows="dynamic", use_container_width=True,
        column_config={
            "Valor alvo": MOEDA,
            "Prioridade": st.column_config.SelectboxColumn(options=["Alta", "Média", "Baixa"]),
        }, key="objetivos")

obj = objetivos.copy()
obj["Valor alvo"] = pd.to_numeric(obj["Valor alvo"], errors="coerce").fillna(0)
obj["Prazo (anos)"] = pd.to_numeric(obj["Prazo (anos)"], errors="coerce").fillna(0)
obj["Já acumulado"] = obj["Objetivo"].map(
    lambda o: float(inv.loc[inv["Objetivo"] == o, "Valor"].sum()))
obj["Aporte mensal"] = obj.apply(
    lambda r: fin.aporte_para_meta(r["Valor alvo"], r["Já acumulado"], r["Prazo (anos)"], rentab),
    axis=1)

# aposentadoria entra como o objetivo principal
res_apos = fin.calcular_aposentadoria(
    renda_total, perc_renda, idade_atual, idade_apos, patrimonio_apos, taxa_retirada, rentab)

aportes_objetivos = float(obj["Aporte mensal"].sum())
total_aportes = aportes_objetivos + res_apos.aporte_mensal

with abas[3]:
    st.dataframe(
        obj, use_container_width=True, hide_index=True,
        column_config={"Valor alvo": MOEDA, "Já acumulado": MOEDA, "Aporte mensal": MOEDA})
    st.metric("Aportes mensais para objetivos (fora aposentadoria)", brl(aportes_objetivos))


# =========================================================== Aposentadoria ==
with abas[4]:
    st.subheader("🌴 Aposentadoria — o objetivo principal")
    c1, c2, c3 = st.columns(3)
    c1.metric("Renda mensal desejada", brl(res_apos.renda_desejada_mensal),
              help=f"{perc_renda:.0%} da renda atual")
    c2.metric("MONTANTE NECESSÁRIO", brl(res_apos.montante_necessario),
              help="Renda anual desejada ÷ taxa de retirada (regra dos 4%)")
    c3.metric("APORTE MENSAL NECESSÁRIO", brl(res_apos.aporte_mensal),
              help=f"Para acumular a meta em {res_apos.anos} anos")

    c4, c5, c6 = st.columns(3)
    c4.metric("Patrimônio hoje (aposentadoria)", brl(res_apos.patrimonio_atual))
    c5.metric("Valor futuro sem novos aportes", brl(res_apos.valor_futuro_patrimonio))
    c6.metric("Falta acumular", brl(res_apos.falta_acumular))

    if total_aportes <= saldo_mensal:
        st.success(f"✅ O plano cabe no orçamento: aportes de {brl_md(total_aportes)} "
                   f"para um saldo mensal de {brl_md(saldo_mensal)}.")
    else:
        st.error(f"⚠️ O plano NÃO cabe: aportes de {brl_md(total_aportes)} superam o saldo "
                 f"mensal de {brl_md(saldo_mensal)}. Ajuste despesas, prazos ou premissas.")

    # projeção ano a ano
    proj = fin.projecao_patrimonio(
        res_apos.patrimonio_atual, res_apos.aporte_mensal, res_apos.anos, rentab)
    if proj:
        df_proj = pd.DataFrame({
            "Idade": [idade_atual + ano for ano, *_ in proj],
            "Patrimônio projetado": [fim for _, fim, *_ in proj],
            "Meta": res_apos.montante_necessario,
        })
        df_long = df_proj.melt("Idade", var_name="Série", value_name="Valor")
        linha = alt.Chart(df_long).mark_line(point=False).encode(
            x=alt.X("Idade:Q", title="Idade"),
            y=alt.Y("Valor:Q", title="Patrimônio (R$)", axis=alt.Axis(format="~s")),
            color=alt.Color("Série:N", scale=alt.Scale(
                domain=["Patrimônio projetado", "Meta"], range=["#2E75B6", "#C0504D"])),
            tooltip=["Idade", "Série", alt.Tooltip("Valor:Q", format=",.0f")],
        ).properties(height=340, title="Evolução do patrimônio × meta")
        st.altair_chart(linha, use_container_width=True)

    # cenários de taxa de retirada
    st.markdown("**Cenários de taxa de retirada**")
    taxas = [0.03, 0.035, 0.04, 0.045]
    cenarios = pd.DataFrame({
        "Taxa de retirada (%)": [t * 100 for t in taxas],
        "Montante necessário": [
            fin.montante_aposentadoria(res_apos.renda_desejada_mensal, t) for t in taxas],
    })
    cenarios["Aporte mensal"] = cenarios["Montante necessário"].map(
        lambda m: fin.aporte_para_meta(m, res_apos.patrimonio_atual, res_apos.anos, rentab))
    st.dataframe(
        cenarios, use_container_width=True, hide_index=True,
        column_config={
            "Taxa de retirada (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "Montante necessário": MOEDA, "Aporte mensal": MOEDA})


# =============================================================== Início ==
with abas[0]:
    st.subheader("Resumo do seu plano")
    c1, c2, c3 = st.columns(3)
    c1.metric("Renda mensal", brl(renda_total))
    c1.metric("Saldo mensal disponível", brl(saldo_mensal))
    c2.metric("Taxa de poupança", f"{taxa_poupanca:.0%}")
    c2.metric("Patrimônio investido", brl(patrimonio_total))
    c3.metric("Montante p/ aposentadoria", brl(res_apos.montante_necessario))
    c3.metric("Aporte total mensal do plano", brl(total_aportes))

    if total_aportes <= saldo_mensal:
        st.success("✅ Situação: o plano cabe no seu orçamento.")
    else:
        st.warning("⚠️ Situação: o plano não cabe no orçamento — reveja despesas, prazos ou premissas.")

    st.markdown(
        "**Como usar:** ajuste as premissas na barra lateral e preencha as tabelas nas abas "
        "*Orçamento*, *Investimentos* e *Objetivos*. Tudo recalcula na hora. A aba "
        "*Aposentadoria* mostra, a partir da sua renda, quanto você precisa acumular e o "
        "aporte mensal para chegar lá. Em *Exportar*, baixe tudo em Excel.")


# =============================================================== Exportar ==
def gerar_xlsx() -> bytes:
    """Snapshot dos dados e resultados atuais em um arquivo Excel."""
    buffer = BytesIO()
    resumo = pd.DataFrame({
        "Indicador": [
            "Renda mensal", "Despesas mensais", "Saldo mensal", "Taxa de poupança",
            "Patrimônio total", "Patrimônio p/ aposentadoria", "Renda desejada na aposentadoria",
            "Montante necessário", "Aporte mensal p/ aposentadoria",
            "Aporte total do plano", "Anos até a aposentadoria",
        ],
        "Valor": [
            renda_total, despesas_total, saldo_mensal, f"{taxa_poupanca:.1%}",
            patrimonio_total, patrimonio_apos, res_apos.renda_desejada_mensal,
            res_apos.montante_necessario, res_apos.aporte_mensal,
            total_aportes, res_apos.anos,
        ],
    })
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        resumo.to_excel(writer, sheet_name="Resumo", index=False)
        rendas.to_excel(writer, sheet_name="Rendas", index=False)
        despesas.to_excel(writer, sheet_name="Despesas", index=False)
        investimentos.to_excel(writer, sheet_name="Investimentos", index=False)
        obj.to_excel(writer, sheet_name="Objetivos", index=False)
    return buffer.getvalue()


with abas[5]:
    st.subheader("Exportar")
    st.download_button(
        "⬇️ Baixar meus dados em Excel (snapshot)", data=gerar_xlsx(),
        file_name="meu_planejamento_financeiro.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.caption("Snapshot dos números atuais. Para a planilha com fórmulas ao vivo, use o "
               "arquivo `Planejamento_Financeiro.xlsx` do repositório.")
