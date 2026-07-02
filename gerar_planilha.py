# -*- coding: utf-8 -*-
"""
Gera a planilha "Planejamento_Financeiro.xlsx".

Abas:
  1. Início            — instruções, premissas ajustáveis e resumo do plano
  2. Orçamento Familiar — rendas, despesas por categoria e regra 50/30/20
  3. Fluxo Mensal       — acompanhamento Jan–Dez com saldo acumulado
  4. Investimentos      — carteira, alocação por classe e reserva de emergência
  5. Objetivos de Vida  — metas com aporte mensal calculado (PMT)
  6. Aposentadoria      — montante necessário (regra da taxa de retirada),
                          aporte mensal, cenários e projeção ano a ano

Todas as contas ficam como fórmulas do Excel: a planilha continua viva quando
o usuário edita os valores. Inflação, rentabilidade real e taxa de retirada
são parâmetros ajustáveis na aba Início e alimentam todas as fórmulas por
meio de nomes definidos.

Uso:  python3 gerar_planilha.py
"""

from openpyxl import Workbook
from openpyxl.chart import LineChart, PieChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

ARQUIVO = "Planejamento_Financeiro.xlsx"

# ---------------------------------------------------------------- estilos ---
COR_TITULO = "1F4E5F"      # azul-petróleo escuro
COR_SECAO = "2E75B6"       # azul médio
COR_CABECALHO = "D6E4F0"   # azul claro (cabeçalho de tabela)
COR_ENTRADA = "FFF2CC"     # amarelo (célula de entrada)
COR_RESULTADO = "F2F2F2"   # cinza (célula calculada)
COR_DESTAQUE = "C6E0B4"    # verde claro (resultado principal)
COR_VERDE = "C6EFCE"
COR_AMARELO = "FFEB9C"
COR_VERMELHO = "FFC7CE"

FMT_MOEDA = '"R$" #,##0.00'
FMT_MOEDA0 = '"R$" #,##0'
FMT_PCT = "0.0%"

FONTE_TITULO = Font(size=16, bold=True, color="FFFFFF")
FONTE_SECAO = Font(size=11, bold=True, color="FFFFFF")
FONTE_CABECALHO = Font(size=10, bold=True, color="1F4E5F")
FONTE_NEGRITO = Font(bold=True)
FONTE_NOTA = Font(size=9, italic=True, color="595959")

FILL_TITULO = PatternFill("solid", fgColor=COR_TITULO)
FILL_SECAO = PatternFill("solid", fgColor=COR_SECAO)
FILL_CABECALHO = PatternFill("solid", fgColor=COR_CABECALHO)
FILL_ENTRADA = PatternFill("solid", fgColor=COR_ENTRADA)
FILL_RESULTADO = PatternFill("solid", fgColor=COR_RESULTADO)
FILL_DESTAQUE = PatternFill("solid", fgColor=COR_DESTAQUE)
FILL_VERDE = PatternFill("solid", fgColor=COR_VERDE)
FILL_AMARELO = PatternFill("solid", fgColor=COR_AMARELO)
FILL_VERMELHO = PatternFill("solid", fgColor=COR_VERMELHO)

BORDA_FINA = Border(*[Side(style="thin", color="BFBFBF")] * 4)


def titulo(ws, linha, texto, ate_coluna="G"):
    ws.merge_cells(f"B{linha}:{ate_coluna}{linha}")
    c = ws[f"B{linha}"]
    c.value = texto
    c.font = FONTE_TITULO
    c.fill = FILL_TITULO
    c.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[linha].height = 28


def secao(ws, linha, texto, ate_coluna="G"):
    ws.merge_cells(f"B{linha}:{ate_coluna}{linha}")
    c = ws[f"B{linha}"]
    c.value = texto
    c.font = FONTE_SECAO
    c.fill = FILL_SECAO
    c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[linha].height = 20


def cabecalho(ws, linha, colunas_textos):
    for col, texto in colunas_textos.items():
        c = ws[f"{col}{linha}"]
        c.value = texto
        c.font = FONTE_CABECALHO
        c.fill = FILL_CABECALHO
        c.border = BORDA_FINA
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def entrada(cel, valor=None, fmt=None):
    if valor is not None:
        cel.value = valor
    cel.fill = FILL_ENTRADA
    cel.border = BORDA_FINA
    cel.protection = Protection(locked=False)  # única célula editável com a aba protegida
    if fmt:
        cel.number_format = fmt


def resultado(cel, formula, fmt=None, destaque=False, negrito=False):
    cel.value = formula
    cel.fill = FILL_DESTAQUE if destaque else FILL_RESULTADO
    cel.border = BORDA_FINA
    if fmt:
        cel.number_format = fmt
    if negrito or destaque:
        cel.font = FONTE_NEGRITO


def rotulo(cel, texto, negrito=False):
    cel.value = texto
    if negrito:
        cel.font = FONTE_NEGRITO


def nota(cel, texto):
    cel.value = texto
    cel.font = FONTE_NOTA


def larguras(ws, mapa):
    for col, w in mapa.items():
        ws.column_dimensions[col].width = w


# =========================================================== 1. Início ======
def aba_inicio(wb):
    ws = wb.active
    ws.title = "Início"
    larguras(ws, {"A": 2, "B": 44, "C": 18, "D": 26, "E": 30, "F": 16, "G": 16})

    titulo(ws, 2, "PLANEJAMENTO FINANCEIRO FAMILIAR", "E")
    ws.merge_cells("B3:E3")
    nota(ws["B3"], "Orçamento • Investimentos • Objetivos de Vida • Aposentadoria")
    ws["B3"].alignment = Alignment(horizontal="center")

    secao(ws, 5, "COMO USAR", "E")
    instrucoes = [
        "1. Preencha as células AMARELAS — são as suas entradas. Células cinzas são calculadas automaticamente.",
        "2. Ajuste abaixo as premissas (inflação, rentabilidade real e taxa de retirada): toda a planilha recalcula.",
        "3. Na aba 'Orçamento Familiar', lance as rendas e as despesas da família.",
        "4. Na aba 'Investimentos', cadastre sua carteira e vincule cada ativo a um objetivo.",
        "5. Na aba 'Objetivos de Vida', defina metas; o aporte mensal necessário é calculado.",
        "6. A aba 'Aposentadoria' é o objetivo principal: mostra o montante necessário e o aporte mensal.",
    ]
    for i, txt in enumerate(instrucoes):
        ws[f"B{6 + i}"] = txt
        ws[f"B{6 + i}"].font = Font(size=10)
    nota(ws["B12"], "As abas estão protegidas: só as células amarelas aceitam edição (evita quebrar "
                    "fórmulas). Para liberar tudo: Revisão › Desproteger Planilha (sem senha).")

    secao(ws, 13, "PREMISSAS AJUSTÁVEIS  (edite as células amarelas — toda a planilha recalcula)", "E")
    premissas = [
        # (linha, rótulo, valor, formato, nota)
        (14, "Inflação de referência (a.a.)", 0.045, FMT_PCT,
         "Referência: as rentabilidades abaixo são REAIS (acima da inflação)."),
        (15, "Rentabilidade real dos investimentos (a.a.)", 0.05, FMT_PCT,
         "Retorno acima da inflação usado nos objetivos e na aposentadoria."),
        (16, "Taxa de retirada segura (a.a.)", 0.04, FMT_PCT,
         "Regra dos 4%: quanto sacar por ano sem esgotar o patrimônio."),
        (17, "Idade atual", 30, "0", ""),
        (18, "Idade desejada para se aposentar", 65, "0", ""),
        (19, "% da renda atual desejada na aposentadoria", 0.80, FMT_PCT,
         "Quanto da renda de hoje você quer receber quando se aposentar."),
    ]
    for linha, rot, valor, fmt, obs in premissas:
        rotulo(ws[f"B{linha}"], rot)
        entrada(ws[f"C{linha}"], valor, fmt)
        if obs:
            nota(ws[f"D{linha}"], obs)

    secao(ws, 21, "RESUMO DO SEU PLANO", "E")
    resumo = [
        (22, "Renda mensal da família", "=RendaMensal", FMT_MOEDA, False),
        (23, "Despesas mensais (orçado)", "=DespesasMensais", FMT_MOEDA, False),
        (24, "Saldo mensal disponível", "=SaldoMensal", FMT_MOEDA, False),
        (25, "Taxa de poupança", "=IF(RendaMensal>0,SaldoMensal/RendaMensal,0)", FMT_PCT, False),
        (26, "Patrimônio total investido", "=PatrimonioTotal", FMT_MOEDA, False),
        (27, "Aportes mensais planejados (objetivos + aposentadoria)", "=TotalAportes", FMT_MOEDA, False),
        (28, "MONTANTE NECESSÁRIO PARA A APOSENTADORIA", "=MontanteNecessario", FMT_MOEDA0, True),
        (29, "APORTE MENSAL PARA A APOSENTADORIA", "=AporteAposentadoria", FMT_MOEDA, True),
        (30, "Situação do plano",
         '=IF(TotalAportes<=SaldoMensal,"✔ O plano cabe no orçamento","✖ O plano não cabe — ajuste despesas, prazos ou premissas")',
         None, False),
    ]
    for linha, rot, formula, fmt, destaque in resumo:
        rotulo(ws[f"B{linha}"], rot, negrito=destaque)
        resultado(ws[f"C{linha}"], formula, fmt, destaque=destaque)
    ws.merge_cells("C30:E30")

    # semáforos
    ws.conditional_formatting.add(
        "C25", CellIsRule(operator="greaterThanOrEqual", formula=["0.2"], fill=FILL_VERDE))
    ws.conditional_formatting.add(
        "C25", CellIsRule(operator="between", formula=["0.1", "0.2"], fill=FILL_AMARELO))
    ws.conditional_formatting.add(
        "C25", CellIsRule(operator="lessThan", formula=["0.1"], fill=FILL_VERMELHO))
    ws.conditional_formatting.add(
        "C30", FormulaRule(formula=['ISNUMBER(SEARCH("✖",$C$30))'], fill=FILL_VERMELHO))
    ws.conditional_formatting.add(
        "C30", FormulaRule(formula=['ISNUMBER(SEARCH("✔",$C$30))'], fill=FILL_VERDE))

    ws.sheet_view.showGridLines = False
    return ws


# ============================================== 2. Orçamento Familiar =======
def aba_orcamento(wb):
    ws = wb.create_sheet("Orçamento Familiar")
    larguras(ws, {"A": 2, "B": 22, "C": 30, "D": 16, "E": 14, "F": 14, "G": 14})

    titulo(ws, 2, "ORÇAMENTO FAMILIAR MENSAL")

    # ---- rendas -------------------------------------------------------
    secao(ws, 4, "RENDA MENSAL DA FAMÍLIA", "D")
    cabecalho(ws, 5, {"B": "Fonte", "C": "Quem", "D": "Valor (R$)"})
    rendas = [
        ("Salário principal", "Pessoa 1", 7500),
        ("Salário do cônjuge", "Pessoa 2", 4000),
        ("Renda extra / freelance", "Pessoa 1", 500),
        ("", "", None),
        ("", "", None),
        ("", "", None),
    ]
    for i, (fonte, quem, valor) in enumerate(rendas):
        linha = 6 + i
        entrada(ws[f"B{linha}"], fonte or None)
        entrada(ws[f"C{linha}"], quem or None)
        entrada(ws[f"D{linha}"], valor, FMT_MOEDA)
    rotulo(ws["B12"], "TOTAL DE RENDAS", negrito=True)
    resultado(ws["D12"], "=SUM(D6:D11)", FMT_MOEDA, destaque=True)

    # ---- despesas -----------------------------------------------------
    secao(ws, 14, "DESPESAS MENSAIS")
    cabecalho(ws, 15, {"B": "Categoria", "C": "Item", "D": "Tipo",
                       "E": "Orçado (R$)", "F": "Realizado (R$)", "G": "Diferença"})
    despesas = [
        ("Moradia", "Aluguel / financiamento", "Necessidade", 1800),
        ("Moradia", "Condomínio", "Necessidade", 400),
        ("Moradia", "Energia elétrica", "Necessidade", 250),
        ("Moradia", "Água", "Necessidade", 100),
        ("Moradia", "Internet / telefone", "Necessidade", 150),
        ("Alimentação", "Supermercado", "Necessidade", 1200),
        ("Alimentação", "Restaurantes / delivery", "Desejo", 400),
        ("Transporte", "Combustível", "Necessidade", 400),
        ("Transporte", "Manutenção / seguro do carro", "Necessidade", 200),
        ("Transporte", "Transporte público / apps", "Necessidade", 100),
        ("Saúde", "Plano de saúde", "Necessidade", 600),
        ("Saúde", "Farmácia", "Necessidade", 150),
        ("Educação", "Escola / faculdade", "Necessidade", 500),
        ("Educação", "Cursos / livros", "Necessidade", 100),
        ("Lazer", "Streaming / assinaturas", "Desejo", 80),
        ("Lazer", "Passeios / viagens", "Desejo", 300),
        ("Dívidas", "Cartão de crédito (parcelas)", "Necessidade", 300),
        ("Dívidas", "Empréstimos", "Necessidade", 0),
        ("Outros", "Vestuário", "Desejo", 200),
        ("Outros", "Imprevistos", "Necessidade", 150),
        ("", "", "", None),
        ("", "", "", None),
        ("", "", "", None),
    ]
    linha_ini, linha_fim = 16, 16 + len(despesas) - 1          # 16..38
    dv_tipo = DataValidation(type="list", formula1='"Necessidade,Desejo"', allow_blank=True)
    ws.add_data_validation(dv_tipo)
    for i, (cat, item, tipo, orcado) in enumerate(despesas):
        linha = linha_ini + i
        entrada(ws[f"B{linha}"], cat or None)
        entrada(ws[f"C{linha}"], item or None)
        entrada(ws[f"D{linha}"], tipo or None)
        entrada(ws[f"E{linha}"], orcado, FMT_MOEDA)
        entrada(ws[f"F{linha}"], None, FMT_MOEDA)
        resultado(ws[f"G{linha}"], f'=IF(E{linha}="","",E{linha}-F{linha})', FMT_MOEDA)
        dv_tipo.add(ws[f"D{linha}"])
    linha_total = linha_fim + 1                                 # 39
    rotulo(ws[f"B{linha_total}"], "TOTAL DE DESPESAS", negrito=True)
    resultado(ws[f"E{linha_total}"], f"=SUM(E{linha_ini}:E{linha_fim})", FMT_MOEDA, destaque=True)
    resultado(ws[f"F{linha_total}"], f"=SUM(F{linha_ini}:F{linha_fim})", FMT_MOEDA, destaque=True)
    ws.conditional_formatting.add(
        f"G{linha_ini}:G{linha_fim}",
        CellIsRule(operator="lessThan", formula=["0"], fill=FILL_VERMELHO))

    # ---- resultado ----------------------------------------------------
    secao(ws, 41, "RESULTADO DO MÊS", "E")
    rotulo(ws["B42"], "Saldo mensal (orçado)", negrito=True)
    resultado(ws["E42"], f"=D12-E{linha_total}", FMT_MOEDA, destaque=True)
    rotulo(ws["B43"], "Saldo mensal (realizado)")
    resultado(ws["E43"], f"=D12-F{linha_total}", FMT_MOEDA)
    rotulo(ws["B44"], "Taxa de poupança (orçado)")
    resultado(ws["E44"], "=IF(D12>0,E42/D12,0)", FMT_PCT)

    # ---- regra 50/30/20 ----------------------------------------------
    secao(ws, 46, "REGRA 50/30/20  (referência de equilíbrio do orçamento)", "G")
    cabecalho(ws, 47, {"B": "Grupo", "E": "Seu valor", "F": "Referência", "G": "Situação"})
    grupos = [
        (48, "Necessidades (50%)",
         f'=SUMIF(D{linha_ini}:D{linha_fim},"Necessidade",E{linha_ini}:E{linha_fim})',
         "=0.5*D12", '=IF(E48<=F48,"✔ OK","✖ Acima")'),
        (49, "Desejos (30%)",
         f'=SUMIF(D{linha_ini}:D{linha_fim},"Desejo",E{linha_ini}:E{linha_fim})',
         "=0.3*D12", '=IF(E49<=F49,"✔ OK","✖ Acima")'),
        (50, "Poupança / investimentos (20%)", "=E42",
         "=0.2*D12", '=IF(E50>=F50,"✔ OK","✖ Abaixo")'),
    ]
    for linha, rot, f_valor, f_ref, f_status in grupos:
        rotulo(ws[f"B{linha}"], rot)
        resultado(ws[f"E{linha}"], f_valor, FMT_MOEDA)
        resultado(ws[f"F{linha}"], f_ref, FMT_MOEDA)
        resultado(ws[f"G{linha}"], f_status)
    ws.conditional_formatting.add(
        "G48:G50", FormulaRule(formula=['ISNUMBER(SEARCH("✖",G48))'], fill=FILL_VERMELHO))
    ws.conditional_formatting.add(
        "G48:G50", FormulaRule(formula=['ISNUMBER(SEARCH("✔",G48))'], fill=FILL_VERDE))

    ws.freeze_panes = "A4"
    ws.sheet_view.showGridLines = False
    return ws


# ==================================================== 3. Fluxo Mensal =======
def aba_fluxo(wb):
    ws = wb.create_sheet("Fluxo Mensal")
    larguras(ws, {"A": 2, "B": 14, "C": 15, "D": 15, "E": 18, "F": 15, "G": 16})

    titulo(ws, 2, "FLUXO DE CAIXA MENSAL")
    nota(ws["B3"], "Os meses já vêm ligados ao orçamento; substitua pelas suas realizações conforme o ano avança.")

    cabecalho(ws, 4, {"B": "Mês", "C": "Renda", "D": "Despesas",
                      "E": "Aportes (objetivos + aposentadoria)", "F": "Saldo do mês", "G": "Acumulado"})
    meses = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
             "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
    for i, mes in enumerate(meses):
        linha = 5 + i
        rotulo(ws[f"B{linha}"], mes)
        ws[f"B{linha}"].border = BORDA_FINA
        entrada(ws[f"C{linha}"], "=RendaMensal", FMT_MOEDA)
        entrada(ws[f"D{linha}"], "=DespesasMensais", FMT_MOEDA)
        entrada(ws[f"E{linha}"], "=TotalAportes", FMT_MOEDA)
        resultado(ws[f"F{linha}"], f"=C{linha}-D{linha}-E{linha}", FMT_MOEDA)
        if i == 0:
            resultado(ws[f"G{linha}"], f"=F{linha}", FMT_MOEDA)
        else:
            resultado(ws[f"G{linha}"], f"=G{linha - 1}+F{linha}", FMT_MOEDA)
    rotulo(ws["B17"], "TOTAL DO ANO", negrito=True)
    for col in "CDEF":
        resultado(ws[f"{col}17"], f"=SUM({col}5:{col}16)", FMT_MOEDA, destaque=True)

    grafico = LineChart()
    grafico.title = "Saldo acumulado no ano"
    grafico.height = 8
    grafico.width = 20
    grafico.y_axis.numFmt = FMT_MOEDA0
    dados = Reference(ws, min_col=7, min_row=4, max_row=16)
    cats = Reference(ws, min_col=2, min_row=5, max_row=16)
    grafico.add_data(dados, titles_from_data=True)
    grafico.set_categories(cats)
    ws.add_chart(grafico, "B20")

    ws.freeze_panes = "A5"
    ws.sheet_view.showGridLines = False
    return ws


# =================================================== 4. Investimentos =======
def aba_investimentos(wb):
    ws = wb.create_sheet("Investimentos")
    larguras(ws, {"A": 2, "B": 30, "C": 16, "D": 20, "E": 16, "F": 13, "G": 18, "H": 24})

    titulo(ws, 2, "CARTEIRA DE INVESTIMENTOS", "H")

    cabecalho(ws, 4, {"B": "Ativo", "C": "Classe", "D": "Instituição", "E": "Valor atual (R$)",
                      "F": "% da carteira", "G": "Rentab. esperada (a.a.)", "H": "Objetivo vinculado"})
    ativos = [
        ("Tesouro Selic", "Renda Fixa", "Corretora", 12000, 0.105, "Reserva de emergência"),
        ("CDB liquidez diária", "Renda Fixa", "Banco", 5000, 0.10, "Reserva de emergência"),
        ("Tesouro IPCA+ 2045", "Renda Fixa", "Corretora", 20000, 0.11, "Aposentadoria"),
        ("Ações / ETF Ibovespa", "Ações", "Corretora", 10000, 0.12, "Aposentadoria"),
        ("ETF exterior (S&P 500)", "Exterior", "Corretora", 8000, 0.12, "Aposentadoria"),
        ("Fundos imobiliários", "FIIs", "Corretora", 6000, 0.10, "Aposentadoria"),
        ("Previdência privada (PGBL/VGBL)", "Previdência", "Seguradora", 15000, 0.09, "Aposentadoria"),
        ("Poupança", "Caixa", "Banco", 2000, 0.06, "Entrada da casa"),
        ("", "", "", None, None, ""),
        ("", "", "", None, None, ""),
        ("", "", "", None, None, ""),
        ("", "", "", None, None, ""),
    ]
    linha_ini, linha_fim = 5, 5 + len(ativos) - 1               # 5..16
    dv_classe = DataValidation(
        type="list", formula1='"Renda Fixa,Ações,FIIs,Exterior,Previdência,Caixa"', allow_blank=True)
    dv_objetivo = DataValidation(type="list", formula1="ObjetivosLista", allow_blank=True)
    ws.add_data_validation(dv_classe)
    ws.add_data_validation(dv_objetivo)
    for i, (ativo, classe, inst, valor, rent, obj) in enumerate(ativos):
        linha = linha_ini + i
        entrada(ws[f"B{linha}"], ativo or None)
        entrada(ws[f"C{linha}"], classe or None)
        entrada(ws[f"D{linha}"], inst or None)
        entrada(ws[f"E{linha}"], valor, FMT_MOEDA)
        resultado(ws[f"F{linha}"], f'=IF(E{linha}="","",E{linha}/$E$17)', FMT_PCT)
        entrada(ws[f"G{linha}"], rent, FMT_PCT)
        entrada(ws[f"H{linha}"], obj or None)
        dv_classe.add(ws[f"C{linha}"])
        dv_objetivo.add(ws[f"H{linha}"])
    rotulo(ws["B17"], "PATRIMÔNIO TOTAL", negrito=True)
    resultado(ws["E17"], f"=SUM(E{linha_ini}:E{linha_fim})", FMT_MOEDA, destaque=True)

    # ---- alocação por classe -----------------------------------------
    secao(ws, 19, "ALOCAÇÃO POR CLASSE", "D")
    cabecalho(ws, 20, {"B": "Classe", "C": "Valor (R$)", "D": "%"})
    classes = ["Renda Fixa", "Ações", "FIIs", "Exterior", "Previdência", "Caixa"]
    for i, classe in enumerate(classes):
        linha = 21 + i
        rotulo(ws[f"B{linha}"], classe)
        ws[f"B{linha}"].border = BORDA_FINA
        resultado(ws[f"C{linha}"],
                  f'=SUMIF($C${linha_ini}:$C${linha_fim},B{linha},$E${linha_ini}:$E${linha_fim})',
                  FMT_MOEDA)
        resultado(ws[f"D{linha}"], f"=IF($E$17>0,C{linha}/$E$17,0)", FMT_PCT)

    pizza = PieChart()
    pizza.title = "Alocação da carteira"
    pizza.height = 8
    pizza.width = 12
    dados = Reference(ws, min_col=3, min_row=21, max_row=26)
    labels = Reference(ws, min_col=2, min_row=21, max_row=26)
    pizza.add_data(dados)
    pizza.set_categories(labels)
    ws.add_chart(pizza, "F19")

    # ---- reserva de emergência e aposentadoria ------------------------
    secao(ws, 29, "RESERVA DE EMERGÊNCIA E APOSENTADORIA", "D")
    rotulo(ws["B30"], "Alvo da reserva (6× despesas mensais)")
    resultado(ws["C30"], "=6*DespesasMensais", FMT_MOEDA)
    rotulo(ws["B31"], "Reserva atual")
    resultado(ws["C31"],
              f'=SUMIF($H${linha_ini}:$H${linha_fim},"Reserva de emergência",$E${linha_ini}:$E${linha_fim})',
              FMT_MOEDA)
    rotulo(ws["B32"], "Progresso da reserva")
    resultado(ws["C32"], "=IF(C30>0,MIN(1,C31/C30),0)", FMT_PCT)
    rotulo(ws["B33"], "Patrimônio destinado à aposentadoria", negrito=True)
    resultado(ws["C33"],
              f'=SUMIF($H${linha_ini}:$H${linha_fim},"Aposentadoria",$E${linha_ini}:$E${linha_fim})',
              FMT_MOEDA, destaque=True)
    ws.conditional_formatting.add(
        "C32", CellIsRule(operator="greaterThanOrEqual", formula=["1"], fill=FILL_VERDE))
    ws.conditional_formatting.add(
        "C32", CellIsRule(operator="lessThan", formula=["1"], fill=FILL_AMARELO))

    ws.freeze_panes = "A5"
    ws.sheet_view.showGridLines = False
    return ws


# ================================================ 5. Objetivos de Vida ======
def aba_objetivos(wb):
    ws = wb.create_sheet("Objetivos de Vida")
    larguras(ws, {"A": 2, "B": 26, "C": 12, "D": 16, "E": 12, "F": 16, "G": 18, "H": 34})

    titulo(ws, 2, "OBJETIVOS DE VIDA", "H")
    nota(ws["B3"], "O aporte mensal usa a rentabilidade real definida na aba Início. "
                   "'Já acumulado' soma os investimentos vinculados a cada objetivo.")

    cabecalho(ws, 4, {"B": "Objetivo", "C": "Prioridade", "D": "Valor alvo (R$)",
                      "E": "Prazo (anos)", "F": "Já acumulado", "G": "Aporte mensal necessário",
                      "H": "Observação"})

    def f_acumulado(linha):
        return f"=SUMIF('Investimentos'!$H$5:$H$16,B{linha},'Investimentos'!$E$5:$E$16)"

    def f_aporte(linha):
        return (f"=IF(AND(D{linha}>0,E{linha}>0),"
                f"MAX(0,-PMT(RentabilidadeReal/12,E{linha}*12,-F{linha},D{linha})),\"\")")

    objetivos = [
        # (rótulo, prioridade, alvo, prazo, observação) — alvo None => fórmula própria
        ("Reserva de emergência", "Alta", "=6*DespesasMensais", 3, "Base de tudo: 6 meses de despesas."),
        ("Entrada da casa", "Alta", 80000, 10, ""),
        ("Trocar de carro", "Média", 40000, 8, ""),
        ("Viagem em família", "Média", 15000, 3, ""),
        ("Educação dos filhos", "Alta", 100000, 15, ""),
        ("", "", None, None, ""),
        ("", "", None, None, ""),
    ]
    dv_prioridade = DataValidation(type="list", formula1='"Alta,Média,Baixa"', allow_blank=True)
    ws.add_data_validation(dv_prioridade)
    for i, (obj, prio, alvo, prazo, obs) in enumerate(objetivos):
        linha = 5 + i
        entrada(ws[f"B{linha}"], obj or None)
        entrada(ws[f"C{linha}"], prio or None)
        entrada(ws[f"D{linha}"], alvo, FMT_MOEDA)
        entrada(ws[f"E{linha}"], prazo, "0")
        resultado(ws[f"F{linha}"], f_acumulado(linha), FMT_MOEDA)
        resultado(ws[f"G{linha}"], f_aporte(linha), FMT_MOEDA)
        nota(ws[f"H{linha}"], obs)
        dv_prioridade.add(ws[f"C{linha}"])

    # linha 12: aposentadoria (objetivo principal — detalhado na própria aba)
    entrada(ws["B12"], "Aposentadoria")
    entrada(ws["C12"], "Alta")
    resultado(ws["D12"], "=MontanteNecessario", FMT_MOEDA0)
    resultado(ws["E12"], "=IdadeAposentadoria-IdadeAtual", "0")
    resultado(ws["F12"], "='Investimentos'!C33", FMT_MOEDA)
    resultado(ws["G12"], "=AporteAposentadoria", FMT_MOEDA)
    nota(ws["H12"], "OBJETIVO PRINCIPAL — detalhes na aba Aposentadoria.")
    ws["B12"].font = FONTE_NEGRITO

    rotulo(ws["B13"], "TOTAL DE APORTES MENSAIS", negrito=True)
    resultado(ws["G13"], "=SUM(G5:G12)", FMT_MOEDA, destaque=True)

    secao(ws, 15, "OS APORTES CABEM NO ORÇAMENTO?", "E")
    rotulo(ws["B16"], "Saldo mensal disponível (do orçamento)")
    resultado(ws["C16"], "=SaldoMensal", FMT_MOEDA)
    rotulo(ws["B17"], "Sobra após os aportes")
    resultado(ws["C17"], "=SaldoMensal-G13", FMT_MOEDA)
    rotulo(ws["B18"], "Situação", negrito=True)
    resultado(ws["C18"],
              '=IF(G13<=SaldoMensal,"✔ Sim — os aportes cabem no saldo mensal",'
              '"✖ Não — reveja despesas, prazos ou objetivos")')
    ws.merge_cells("C18:F18")
    ws.conditional_formatting.add(
        "C18", FormulaRule(formula=['ISNUMBER(SEARCH("✖",$C$18))'], fill=FILL_VERMELHO))
    ws.conditional_formatting.add(
        "C18", FormulaRule(formula=['ISNUMBER(SEARCH("✔",$C$18))'], fill=FILL_VERDE))
    ws.conditional_formatting.add(
        "C17", CellIsRule(operator="lessThan", formula=["0"], fill=FILL_VERMELHO))

    ws.freeze_panes = "A5"
    ws.sheet_view.showGridLines = False
    return ws


# =================================================== 6. Aposentadoria =======
PROJECAO_INI, PROJECAO_FIM = 35, 95   # até 60 anos de projeção


def aba_aposentadoria(wb):
    ws = wb.create_sheet("Aposentadoria")
    larguras(ws, {"A": 2, "B": 40, "C": 18, "D": 18, "E": 16, "F": 20, "G": 18})

    titulo(ws, 2, "APOSENTADORIA — O OBJETIVO PRINCIPAL")

    # ---- dados e premissas --------------------------------------------
    secao(ws, 4, "DADOS E PREMISSAS  (ajuste na aba Início)", "E")
    dados = [
        (5, "Idade atual", "=IdadeAtual", "0"),
        (6, "Idade para se aposentar", "=IdadeAposentadoria", "0"),
        (7, "Anos até a aposentadoria", "=IdadeAposentadoria-IdadeAtual", "0"),
        (8, "Renda mensal atual da família", "=RendaMensal", FMT_MOEDA),
        (9, "% da renda desejada na aposentadoria", "=PercRendaApos", FMT_PCT),
        (10, "Rentabilidade real dos investimentos (a.a.)", "=RentabilidadeReal", FMT_PCT),
        (11, "Taxa de retirada segura (a.a.)", "=TaxaRetirada", FMT_PCT),
    ]
    for linha, rot, formula, fmt in dados:
        rotulo(ws[f"B{linha}"], rot)
        resultado(ws[f"C{linha}"], formula, fmt)

    # ---- o número da aposentadoria ------------------------------------
    secao(ws, 13, "O NÚMERO DA SUA APOSENTADORIA", "E")
    rotulo(ws["B14"], "Renda mensal desejada na aposentadoria")
    resultado(ws["C14"], "=C8*C9", FMT_MOEDA)
    rotulo(ws["B15"], "Renda anual desejada")
    resultado(ws["C15"], "=C14*12", FMT_MOEDA)
    rotulo(ws["B16"], "MONTANTE NECESSÁRIO (renda anual ÷ taxa de retirada)", negrito=True)
    resultado(ws["C16"], "=IF(C11>0,C15/C11,0)", FMT_MOEDA0, destaque=True)
    nota(ws["D16"], "Com retirada de 4%, equivale a 300× a renda mensal desejada.")
    rotulo(ws["B17"], "Patrimônio atual destinado à aposentadoria")
    resultado(ws["C17"], "='Investimentos'!C33", FMT_MOEDA)
    rotulo(ws["B18"], "Valor futuro do patrimônio atual (sem novos aportes)")
    resultado(ws["C18"], "=IF(C7>0,C17*(1+C10)^C7,C17)", FMT_MOEDA0)
    rotulo(ws["B19"], "Falta acumular (além do crescimento do patrimônio atual)")
    resultado(ws["C19"], "=MAX(0,C16-C18)", FMT_MOEDA0)
    rotulo(ws["B20"], "APORTE MENSAL NECESSÁRIO", negrito=True)
    resultado(ws["C20"], "=IF(C7>0,MAX(0,-PMT(C10/12,C7*12,-C17,C16)),0)", FMT_MOEDA, destaque=True)
    rotulo(ws["B21"], "Situação frente ao orçamento", negrito=True)
    resultado(ws["C21"],
              '=IF(C20<=SaldoMensal,"✔ O aporte cabe no seu saldo mensal",'
              '"✖ Aporte maior que o saldo — ajuste premissas, prazo ou orçamento")')
    ws.merge_cells("C21:F21")
    ws.conditional_formatting.add(
        "C21", FormulaRule(formula=['ISNUMBER(SEARCH("✖",$C$21))'], fill=FILL_VERMELHO))
    ws.conditional_formatting.add(
        "C21", FormulaRule(formula=['ISNUMBER(SEARCH("✔",$C$21))'], fill=FILL_VERDE))

    # ---- cenários ------------------------------------------------------
    secao(ws, 23, "CENÁRIOS", "G")
    cabecalho(ws, 24, {"B": "Taxa de retirada", "C": "Montante necessário",
                       "E": "Aposentar aos", "F": "Aporte mensal necessário"})
    for i, taxa in enumerate([0.03, 0.035, 0.04, 0.045]):
        linha = 25 + i
        entrada(ws[f"B{linha}"], taxa, FMT_PCT)
        resultado(ws[f"C{linha}"], f"=IF(B{linha}>0,$C$15/B{linha},0)", FMT_MOEDA0)
    idades = ["=IdadeAposentadoria-5", "=IdadeAposentadoria", "=IdadeAposentadoria+5"]
    for i, idade in enumerate(idades):
        linha = 25 + i
        resultado(ws[f"E{linha}"], idade, "0")
        resultado(ws[f"F{linha}"],
                  f"=IF(E{linha}>IdadeAtual,"
                  f"MAX(0,-PMT($C$10/12,(E{linha}-IdadeAtual)*12,-$C$17,$C$16)),0)",
                  FMT_MOEDA)

    # ---- projeção ano a ano --------------------------------------------
    secao(ws, 30, "PROJEÇÃO ANO A ANO  (com o aporte mensal necessário)", "G")
    nota(ws["B31"], "Valores em moeda de hoje (a rentabilidade usada é real, acima da inflação).")
    cabecalho(ws, 34, {"B": "Idade", "C": "Patrimônio (início)", "D": "Aportes no ano",
                       "E": "Rendimentos", "F": "Patrimônio (fim)", "G": "Meta (montante)"})
    for linha in range(PROJECAO_INI, PROJECAO_FIM + 1):
        if linha == PROJECAO_INI:
            f_idade = "=IF(IdadeAtual<IdadeAposentadoria,IdadeAtual,\"\")"
            f_inicio = f'=IF(B{linha}="","",$C$17)'
        else:
            f_idade = (f'=IF(B{linha - 1}="","",'
                       f'IF(B{linha - 1}+1>=IdadeAposentadoria,"",B{linha - 1}+1))')
            f_inicio = f'=IF(B{linha}="","",F{linha - 1})'
        # capitalização mensal (idêntica ao PMT): a curva fecha exatamente na meta
        f_fim = (f'=IF(B{linha}="","",C{linha}*(1+$C$10/12)^12'
                 f'+$C$20*(((1+$C$10/12)^12-1)/($C$10/12)))')
        resultado(ws[f"B{linha}"], f_idade, "0")
        resultado(ws[f"C{linha}"], f_inicio, FMT_MOEDA0)
        resultado(ws[f"D{linha}"], f'=IF(B{linha}="","",$C$20*12)', FMT_MOEDA0)
        resultado(ws[f"E{linha}"], f'=IF(B{linha}="","",F{linha}-C{linha}-D{linha})', FMT_MOEDA0)
        resultado(ws[f"F{linha}"], f_fim, FMT_MOEDA0)
        resultado(ws[f"G{linha}"], f'=IF(B{linha}="","",$C$16)', FMT_MOEDA0)

    grafico = LineChart()
    grafico.title = "Evolução do patrimônio × meta"
    grafico.height = 10
    grafico.width = 24
    grafico.y_axis.numFmt = FMT_MOEDA0
    dados = Reference(ws, min_col=6, max_col=7, min_row=34, max_row=PROJECAO_FIM)
    cats = Reference(ws, min_col=2, min_row=PROJECAO_INI, max_row=PROJECAO_FIM)
    grafico.add_data(dados, titles_from_data=True)
    grafico.set_categories(cats)
    ws.add_chart(grafico, "I5")

    ws.freeze_panes = "A5"
    ws.sheet_view.showGridLines = False
    return ws


# ============================================================== nomes =======
def definir_nomes(wb):
    nomes = {
        "Inflacao": "'Início'!$C$14",
        "RentabilidadeReal": "'Início'!$C$15",
        "TaxaRetirada": "'Início'!$C$16",
        "IdadeAtual": "'Início'!$C$17",
        "IdadeAposentadoria": "'Início'!$C$18",
        "PercRendaApos": "'Início'!$C$19",
        "RendaMensal": "'Orçamento Familiar'!$D$12",
        "DespesasMensais": "'Orçamento Familiar'!$E$39",
        "SaldoMensal": "'Orçamento Familiar'!$E$42",
        "PatrimonioTotal": "'Investimentos'!$E$17",
        "ObjetivosLista": "'Objetivos de Vida'!$B$5:$B$12",
        "TotalAportes": "'Objetivos de Vida'!$G$13",
        "MontanteNecessario": "'Aposentadoria'!$C$16",
        "AporteAposentadoria": "'Aposentadoria'!$C$20",
    }
    for nome, ref in nomes.items():
        wb.defined_names.add(DefinedName(nome, attr_text=ref))


def proteger_abas(wb):
    """Protege cada aba deixando apenas as células amarelas (entrada) editáveis.

    É proteção de USABILIDADE — evita apagar fórmulas por acidente. Não é
    segurança: sem senha, o usuário pode liberar em Revisão > Desproteger Planilha
    caso queira editar a estrutura.
    """
    for ws in wb.worksheets:
        ws.protection.sheet = True               # sem senha: fácil de desproteger
        ws.protection.selectLockedCells = False  # ainda dá para selecionar tudo
        ws.protection.selectUnlockedCells = False
        ws.protection.formatCells = False        # permite ajustar formatação, se quiser


def main():
    wb = Workbook()
    aba_inicio(wb)
    aba_orcamento(wb)
    aba_fluxo(wb)
    aba_investimentos(wb)
    aba_objetivos(wb)
    aba_aposentadoria(wb)
    definir_nomes(wb)
    proteger_abas(wb)
    wb.save(ARQUIVO)
    print(f"Planilha gerada: {ARQUIVO}")


if __name__ == "__main__":
    main()
