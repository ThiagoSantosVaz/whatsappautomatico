# 💰 Planejamento Financeiro Familiar

Duas formas de usar o mesmo plano financeiro — do orçamento à aposentadoria:

1. **Planilha Excel** — `Planejamento_Financeiro.xlsx`, com fórmulas ao vivo.
2. **App web (Streamlit)** — `streamlit_app.py`, interativo, com gráficos e exportação.

## O que o plano cobre

1. **Início** — instruções, premissas ajustáveis (inflação de referência, rentabilidade real e taxa de retirada segura) e o resumo do plano.
2. **Orçamento Familiar** — rendas, despesas por categoria (orçado × realizado) e a regra 50/30/20.
3. **Fluxo Mensal** — acompanhamento Jan–Dez com gráfico do saldo acumulado.
4. **Investimentos** — carteira, alocação por classe (gráfico de pizza), reserva de emergência e patrimônio vinculado à aposentadoria.
5. **Objetivos de Vida** — metas com aporte mensal necessário calculado por fórmula (PMT).
6. **Aposentadoria (objetivo principal)** — a partir da renda da família, calcula o **montante necessário** (renda anual desejada ÷ taxa de retirada — a regra dos 4%), o **aporte mensal necessário**, cenários alternativos e a projeção ano a ano do patrimônio até a meta.

## Planilha Excel

Todas as contas são fórmulas do Excel: edite as células **amarelas** e a planilha inteira recalcula. As abas ficam **protegidas** (só as células amarelas aceitam edição) para não quebrar fórmulas por acidente — para liberar tudo: *Revisão › Desproteger Planilha* (sem senha). Os valores preenchidos são exemplos.

Para regenerar a planilha:

```bash
pip install openpyxl
python3 gerar_planilha.py
```

## App web (Streamlit)

Mesmo fluxo, de forma interativa: ajuste as premissas na barra lateral, preencha as tabelas e os resultados recalculam na hora. A aba *Aposentadoria* mostra o montante necessário e o aporte mensal, com gráfico de projeção; a aba *Exportar* baixa os números em Excel.

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Estrutura

| Arquivo | Papel |
|---|---|
| `financeiro.py` | Núcleo de cálculo (funções puras: PMT, montante, projeção) |
| `streamlit_app.py` | App web interativo |
| `gerar_planilha.py` | Gera a planilha Excel com fórmulas |
| `Planejamento_Financeiro.xlsx` | Planilha pronta para usar |
