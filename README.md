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

Mesmo fluxo, de forma interativa: ajuste as premissas na barra lateral, preencha as tabelas e os resultados recalculam na hora. A aba *Aposentadoria* mostra o montante necessário e o aporte mensal, com gráfico de projeção; a aba *Dados* salva/carrega o preenchimento e exporta para Excel.

Recursos adicionais:
- **Impostos (IR)** — toggle na barra lateral que aplica uma estimativa de IR como redução na rentabilidade líquida (a aba *Investimentos* sugere a alíquota pela sua carteira: previdência 10%, ações 15%, FIIs 20% etc.).
- **Aportes crescentes** — os aportes podem subir acima da inflação a cada ano (ex.: evolução de carreira), reduzindo o aporte inicial necessário.
- **Valor nominal × hoje** — o montante aparece também em reais do futuro (corrigido pela inflação).
- **Fase de saque (longevidade)** — simula por quantos anos o patrimônio dura na aposentadoria conforme quanto você saca por mês.
- **Salvar/carregar (JSON)** — exporte o preenchimento e importe depois para continuar de onde parou.

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Acesso por assinatura (Hotmart / Kiwify)

O app tem um **gate de login por e-mail**: só quem estiver na lista de assinantes
ativos entra. Como o Streamlit Community Cloud **não recebe webhook nem tem banco**,
o fluxo é dividido em duas peças:

```
Cliente paga no Kiwify/Hotmart
        │  webhook (compra aprovada / cancelamento / reembolso)
        ▼
Automação (Make, Zapier ou Google Apps Script)   ← recebe o webhook
        │  adiciona/remove o e-mail
        ▼
Planilha Google de assinantes (publicada em CSV)
        ▲
        │  o app lê a lista a cada login
App Streamlit  ← faz o login conferindo o e-mail
```

### Configuração

1. **Crie uma Planilha Google** com uma coluna `email` e publique em CSV
   (*Arquivo › Compartilhar › Publicar na web › CSV*).
2. **Ligue o webhook do Kiwify/Hotmart a uma automação** (Make/Zapier) que, a cada
   compra aprovada, adiciona o e-mail do comprador na planilha; e a cada
   cancelamento/reembolso, remove. (No Kiwify: *Apps › Webhooks*; no Hotmart:
   *Ferramentas › Webhook/Postback*.)
3. **Configure os segredos** do app (em *Settings › Secrets* no Streamlit Cloud),
   usando `.streamlit/secrets.toml.example` como modelo:
   ```toml
   assinantes_csv_url = "https://docs.google.com/.../pub?output=csv"
   ```
   Para testar antes de ligar o webhook, use a lista fixa `assinantes = [...]`.

> Segurança: o gate por e-mail é leve (não valida a identidade). Para verificação
> forte, dá para evoluir para login Google via `st.login()` (Streamlit ≥ 1.42).
> Nunca versione o `.streamlit/secrets.toml` real (já está no `.gitignore`).

## Estrutura

| Arquivo | Papel |
|---|---|
| `financeiro.py` | Núcleo de cálculo (funções puras: PMT, montante, projeção) |
| `streamlit_app.py` | App web interativo |
| `auth.py` | Gate de acesso por assinatura (login por e-mail) |
| `gerar_planilha.py` | Gera a planilha Excel com fórmulas |
| `Planejamento_Financeiro.xlsx` | Planilha pronta para usar |
