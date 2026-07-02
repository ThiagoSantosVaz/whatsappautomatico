# -*- coding: utf-8 -*-
"""
App web de Planejamento Financeiro Familiar.

Mesmo fluxo da planilha (Orçamento → Investimentos → Objetivos → Aposentadoria),
de forma interativa: o usuário edita as tabelas e os resultados recalculam na hora.
A aposentadoria é o objetivo principal — mostra o montante necessário a partir da
renda e o aporte mensal para chegar lá.

Recursos: impostos (IR estimado), aportes crescentes, valor nominal vs. hoje,
simulação da fase de saque (longevidade) e salvar/carregar os dados (JSON).

Rodar localmente:  streamlit run streamlit_app.py
"""

import json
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
PADROES = {"rendas": RENDAS_PADRAO, "despesas": DESPESAS_PADRAO,
           "investimentos": INVEST_PADRAO, "objetivos": OBJETIVOS_PADRAO}


# ------------------------------------------- estado para salvar/carregar ---
if "nonce" not in st.session_state:
    st.session_state.nonce = 0


def dados_editor(nome: str) -> pd.DataFrame:
    """Dados iniciais de um editor: os importados (se houver) ou o padrão."""
    return st.session_state.get(f"data_{nome}", PADROES[nome])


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

st.sidebar.divider()
considerar_ir = st.sidebar.toggle("Considerar impostos (IR)", value=False,
                                  help="Aplica uma estimativa de IR como redução na rentabilidade líquida.")
ir_rend = st.sidebar.slider("IR estimado sobre rendimentos", 0.0, 0.275, 0.15, 0.005,
                            format="%.3f", disabled=not considerar_ir,
                            help="Sugestão pela sua carteira aparece na aba Investimentos.")
crescimento_aportes = st.sidebar.slider("Crescimento real dos aportes (a.a.)", 0.0, 0.10, 0.0, 0.005,
                                        format="%.3f",
                                        help="Seus aportes sobem acima da inflação a cada ano (ex.: carreira).")

# rentabilidade efetivamente usada nos cálculos
taxa_liq = fin.rentabilidade_liquida(rentab, ir_rend) if considerar_ir else rentab


# ------------------------------------------------------------- cabeçalho ---
st.title("💰 Planejamento Financeiro Familiar")
st.caption("Orçamento • Investimentos • Objetivos de Vida • Aposentadoria — a partir da sua renda.")

abas = st.tabs([
    "🏠 Início", "📊 Orçamento", "📈 Investimentos", "🎯 Objetivos", "🌴 Aposentadoria", "⬇️ Dados",
])


# =============================================================== Orçamento ==
with abas[1]:
    st.subheader("Orçamento familiar mensal")
    col_r, col_d = st.columns(2)
    with col_r:
        st.markdown("**Rendas**")
        rendas = st.data_editor(
            dados_editor("rendas"), num_rows="dynamic", use_container_width=True,
            column_config={"Valor": MOEDA}, key=f"rendas_{st.session_state.nonce}")
    with col_d:
        st.markdown("**Despesas**")
        despesas = st.data_editor(
            dados_editor("despesas"), num_rows="dynamic", use_container_width=True,
            column_config={
                "Valor": MOEDA,
                "Tipo": st.column_config.SelectboxColumn(options=["Necessidade", "Desejo"]),
            }, key=f"despesas_{st.session_state.nonce}")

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
    investimentos = st.data_editor(
        dados_editor("investimentos"), num_rows="dynamic", use_container_width=True,
        column_config={
            "Valor": MOEDA,
            "Classe": st.column_config.SelectboxColumn(options=CLASSES),
        }, key=f"investimentos_{st.session_state.nonce}")

inv = investimentos.copy()
inv["Valor"] = pd.to_numeric(inv["Valor"], errors="coerce").fillna(0)
patrimonio_total = float(inv["Valor"].sum())
patrimonio_apos = float(inv.loc[inv["Objetivo"] == "Aposentadoria", "Valor"].sum())
reserva_atual = float(inv.loc[inv["Objetivo"] == "Reserva de emergência", "Valor"].sum())
reserva_alvo = 6 * despesas_total
aloc = inv.groupby("Classe", as_index=False)["Valor"].sum()
ir_sugerido = fin.carga_tributaria_estimada(dict(zip(aloc["Classe"], aloc["Valor"])))

with abas[2]:
    c1, c2, c3 = st.columns(3)
    c1.metric("Patrimônio total", brl(patrimonio_total))
    c2.metric("Destinado à aposentadoria", brl(patrimonio_apos))
    c3.metric("Reserva de emergência",
              f"{(reserva_atual / reserva_alvo if reserva_alvo else 0):.0%} da meta",
              help=f"Meta: {brl_md(reserva_alvo)} (6× despesas) · Atual: {brl_md(reserva_atual)}")

    if patrimonio_total > 0 and not aloc.empty:
        pizza = alt.Chart(aloc).mark_arc(innerRadius=60).encode(
            theta="Valor:Q", color=alt.Color("Classe:N", title="Classe"),
            tooltip=["Classe", alt.Tooltip("Valor:Q", format=",.2f")],
        ).properties(height=280, title="Alocação por classe")
        st.altair_chart(pizza, use_container_width=True)
    st.caption(f"💡 IR estimado sobre os rendimentos desta carteira: **{ir_sugerido:.1%}**. "
               "Ajuste o campo *IR estimado* na barra lateral para esse valor se quiser "
               "considerar impostos.")


# ============================================================== Objetivos ==
with abas[3]:
    st.subheader("Objetivos de vida")
    st.caption("O aporte mensal usa a rentabilidade líquida das premissas. "
               "O 'já acumulado' vem dos investimentos vinculados a cada objetivo.")
    objetivos = st.data_editor(
        dados_editor("objetivos"), num_rows="dynamic", use_container_width=True,
        column_config={
            "Valor alvo": MOEDA,
            "Prioridade": st.column_config.SelectboxColumn(options=["Alta", "Média", "Baixa"]),
        }, key=f"objetivos_{st.session_state.nonce}")

obj = objetivos.copy()
obj["Valor alvo"] = pd.to_numeric(obj["Valor alvo"], errors="coerce").fillna(0)
obj["Prazo (anos)"] = pd.to_numeric(obj["Prazo (anos)"], errors="coerce").fillna(0)
obj["Já acumulado"] = obj["Objetivo"].map(
    lambda o: float(inv.loc[inv["Objetivo"] == o, "Valor"].sum()))
obj["Aporte mensal"] = obj.apply(
    lambda r: fin.aporte_inicial_para_meta(
        r["Valor alvo"], r["Já acumulado"], int(r["Prazo (anos)"]), taxa_liq, crescimento_aportes),
    axis=1)

# aposentadoria (objetivo principal)
res_apos = fin.calcular_aposentadoria(
    renda_total, perc_renda, idade_atual, idade_apos, patrimonio_apos, taxa_retirada, taxa_liq)
aporte_apos = fin.aporte_inicial_para_meta(
    res_apos.montante_necessario, patrimonio_apos, res_apos.anos, taxa_liq, crescimento_aportes)

aportes_objetivos = float(obj["Aporte mensal"].sum())
total_aportes = aportes_objetivos + aporte_apos

with abas[3]:
    st.dataframe(
        obj, use_container_width=True, hide_index=True,
        column_config={"Valor alvo": MOEDA, "Já acumulado": MOEDA, "Aporte mensal": MOEDA})
    st.metric("Aportes mensais para objetivos (fora aposentadoria)", brl(aportes_objetivos))


# =========================================================== Aposentadoria ==
with abas[4]:
    st.subheader("🌴 Aposentadoria — o objetivo principal")
    rotulo_aporte = "APORTE MENSAL INICIAL" if crescimento_aportes > 0 else "APORTE MENSAL NECESSÁRIO"
    c1, c2, c3 = st.columns(3)
    c1.metric("Renda mensal desejada", brl(res_apos.renda_desejada_mensal),
              help=f"{perc_renda:.0%} da renda atual")
    c2.metric("MONTANTE NECESSÁRIO (hoje)", brl(res_apos.montante_necessario),
              help="Renda anual desejada ÷ taxa de retirada (regra dos 4%)")
    c3.metric(rotulo_aporte, brl(aporte_apos),
              help=f"Para acumular a meta em {res_apos.anos} anos"
                   + (f", começando e subindo {crescimento_aportes:.1%} ao ano" if crescimento_aportes > 0 else ""))

    montante_nominal = fin.para_nominal(res_apos.montante_necessario, res_apos.anos, inflacao)
    c4, c5, c6 = st.columns(3)
    c4.metric("Montante em valor nominal", brl(montante_nominal),
              help=f"O mesmo poder de compra, em reais de daqui a {res_apos.anos} anos "
                   f"(inflação {inflacao:.1%} a.a.)")
    c5.metric("Patrimônio hoje (aposentadoria)", brl(res_apos.patrimonio_atual))
    c6.metric("Rentabilidade usada", f"{taxa_liq:.2%}",
              help="Líquida de IR" if considerar_ir else "Bruta (sem impostos)")

    if total_aportes <= saldo_mensal:
        st.success(f"✅ O plano cabe no orçamento: aportes de {brl_md(total_aportes)} "
                   f"para um saldo mensal de {brl_md(saldo_mensal)}.")
    else:
        st.error(f"⚠️ O plano NÃO cabe: aportes de {brl_md(total_aportes)} superam o saldo "
                 f"mensal de {brl_md(saldo_mensal)}. Ajuste despesas, prazos ou premissas.")

    # projeção da acumulação (com aportes crescentes, se houver)
    proj = fin.projecao_crescente(
        res_apos.patrimonio_atual, aporte_apos, res_apos.anos, taxa_liq, crescimento_aportes)
    if proj:
        df_proj = pd.DataFrame({
            "Idade": [idade_atual + ano for ano, *_ in proj],
            "Patrimônio projetado": [fim for _, fim, *_ in proj],
            "Meta": res_apos.montante_necessario,
        })
        df_long = df_proj.melt("Idade", var_name="Série", value_name="Valor")
        linha = alt.Chart(df_long).mark_line().encode(
            x=alt.X("Idade:Q", title="Idade"),
            y=alt.Y("Valor:Q", title="Patrimônio (R$)", axis=alt.Axis(format="~s")),
            color=alt.Color("Série:N", scale=alt.Scale(
                domain=["Patrimônio projetado", "Meta"], range=["#2E75B6", "#C0504D"])),
            tooltip=["Idade", "Série", alt.Tooltip("Valor:Q", format=",.0f")],
        ).properties(height=320, title="Acumulação: patrimônio × meta")
        st.altair_chart(linha, use_container_width=True)

    # ---- fase de saque (longevidade) ----
    st.markdown("### 💸 Fase de aposentadoria — quanto dura o dinheiro")
    retirada = st.number_input(
        "Quanto pretende sacar por mês (em moeda de hoje)", min_value=0.0,
        value=float(round(res_apos.renda_desejada_mensal, 2)), step=100.0)
    dur = fin.anos_ate_esgotar(res_apos.montante_necessario, retirada, taxa_liq)
    if dur is None:
        st.success(f"♾️ Com {brl_md(retirada)}/mês e retorno real líquido de {taxa_liq:.1%}, "
                   "o patrimônio é praticamente **perpétuo** — você saca menos do que rende.")
    else:
        st.warning(f"⏳ Com {brl_md(retirada)}/mês, o patrimônio **dura ~{dur} anos** "
                   f"(até os {idade_apos + dur} anos). Saque menos ou acumule mais para durar mais.")
    saques = fin.simular_retiradas(res_apos.montante_necessario, retirada, taxa_liq, anos_max=50)
    if saques:
        df_saq = pd.DataFrame({
            "Idade": [idade_apos + ano for ano, _ in saques],
            "Saldo": [saldo for _, saldo in saques],
        })
        area = alt.Chart(df_saq).mark_area(opacity=0.6, color="#2E75B6").encode(
            x=alt.X("Idade:Q", title="Idade"),
            y=alt.Y("Saldo:Q", title="Saldo (R$)", axis=alt.Axis(format="~s")),
            tooltip=["Idade", alt.Tooltip("Saldo:Q", format=",.0f")],
        ).properties(height=240, title="Saldo ao longo da aposentadoria")
        st.altair_chart(area, use_container_width=True)

    # ---- cenários de taxa de retirada ----
    st.markdown("**Cenários de taxa de retirada**")
    taxas = [0.03, 0.035, 0.04, 0.045]
    cenarios = pd.DataFrame({
        "Taxa de retirada (%)": [t * 100 for t in taxas],
        "Montante necessário": [
            fin.montante_aposentadoria(res_apos.renda_desejada_mensal, t) for t in taxas],
    })
    cenarios["Aporte mensal"] = cenarios["Montante necessário"].map(
        lambda m: fin.aporte_inicial_para_meta(
            m, res_apos.patrimonio_atual, res_apos.anos, taxa_liq, crescimento_aportes))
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
        "**Como usar:** ajuste as premissas na barra lateral (inclusive impostos e crescimento "
        "dos aportes) e preencha as tabelas nas abas *Orçamento*, *Investimentos* e *Objetivos*. "
        "Tudo recalcula na hora. A aba *Aposentadoria* mostra quanto você precisa acumular, o "
        "aporte mensal e por quanto tempo o dinheiro dura. Em *Dados*, salve ou carregue seu "
        "preenchimento e exporte para Excel.")


# =============================================================== Dados ==
def snapshot_xlsx() -> bytes:
    buffer = BytesIO()
    resumo = pd.DataFrame({
        "Indicador": [
            "Renda mensal", "Despesas mensais", "Saldo mensal", "Taxa de poupança",
            "Patrimônio total", "Patrimônio p/ aposentadoria", "Renda desejada na aposentadoria",
            "Montante necessário (hoje)", "Montante nominal", "Aporte mensal p/ aposentadoria",
            "Aporte total do plano", "Rentabilidade usada", "Anos até a aposentadoria",
        ],
        "Valor": [
            renda_total, despesas_total, saldo_mensal, f"{taxa_poupanca:.1%}",
            patrimonio_total, patrimonio_apos, res_apos.renda_desejada_mensal,
            res_apos.montante_necessario, montante_nominal, aporte_apos,
            total_aportes, f"{taxa_liq:.2%}", res_apos.anos,
        ],
    })
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        resumo.to_excel(writer, sheet_name="Resumo", index=False)
        rendas.to_excel(writer, sheet_name="Rendas", index=False)
        despesas.to_excel(writer, sheet_name="Despesas", index=False)
        investimentos.to_excel(writer, sheet_name="Investimentos", index=False)
        obj.to_excel(writer, sheet_name="Objetivos", index=False)
    return buffer.getvalue()


def config_json() -> str:
    return json.dumps({
        "premissas": {
            "inflacao": inflacao, "rentab": rentab, "taxa_retirada": taxa_retirada,
            "idade_atual": int(idade_atual), "idade_apos": int(idade_apos),
            "perc_renda": perc_renda, "considerar_ir": considerar_ir,
            "ir_rend": ir_rend, "crescimento_aportes": crescimento_aportes,
        },
        "rendas": rendas.to_dict(orient="list"),
        "despesas": despesas.to_dict(orient="list"),
        "investimentos": investimentos.to_dict(orient="list"),
        "objetivos": objetivos.to_dict(orient="list"),
    }, ensure_ascii=False, indent=2)


with abas[5]:
    st.subheader("Salvar e carregar")
    st.markdown("**Salvar** o preenchimento atual (para continuar depois):")
    st.download_button("💾 Baixar configuração (JSON)", data=config_json(),
                       file_name="meu_planejamento.json", mime="application/json")

    st.markdown("**Carregar** um arquivo salvo:")
    up = st.file_uploader("Selecione um JSON exportado aqui", type=["json"])
    if up is not None and st.button("Carregar dados do arquivo"):
        try:
            cfg = json.load(up)
            for nome in PADROES:
                if nome in cfg:
                    st.session_state[f"data_{nome}"] = pd.DataFrame(cfg[nome])
            st.session_state.nonce += 1  # força os editores a recarregarem
            st.success("Dados carregados! As tabelas foram atualizadas. "
                       "Reajuste as premissas na barra lateral conforme o arquivo, se quiser.")
            st.rerun()
        except Exception as e:
            st.error(f"Não consegui ler o arquivo: {e}")

    st.divider()
    st.markdown("**Exportar para Excel** (snapshot dos números atuais):")
    st.download_button(
        "⬇️ Baixar Excel", data=snapshot_xlsx(),
        file_name="meu_planejamento_financeiro.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.caption("Para a planilha com fórmulas ao vivo, use o `Planejamento_Financeiro.xlsx` do repositório.")
