# -*- coding: utf-8 -*-
"""
Núcleo de cálculo do planejamento financeiro.

Funções puras (sem dependência de Streamlit ou Excel) para serem usadas tanto
pelo app web quanto por testes. Todas as taxas são REAIS (acima da inflação) e
anuais, salvo indicação em contrário; a capitalização dos aportes é mensal, para
bater exatamente com a função PMT usada na planilha.
"""

from __future__ import annotations

from dataclasses import dataclass


def aporte_para_meta(meta: float, valor_atual: float, anos: float, taxa_anual: float) -> float:
    """Aporte MENSAL necessário para sair de `valor_atual` e chegar em `meta`
    em `anos`, com `taxa_anual` real. Equivale ao PMT do Excel. Nunca negativo."""
    if anos <= 0 or meta <= 0:
        return 0.0
    n = anos * 12
    r = taxa_anual / 12
    if r == 0:
        aporte = (meta - valor_atual) / n
    else:
        aporte = (meta - valor_atual * (1 + r) ** n) * r / ((1 + r) ** n - 1)
    return max(0.0, aporte)


def montante_aposentadoria(renda_mensal_desejada: float, taxa_retirada: float) -> float:
    """Montante necessário: renda anual desejada ÷ taxa de retirada segura.
    Com 4%, equivale a 300× a renda mensal desejada (regra dos 4%)."""
    if taxa_retirada <= 0:
        return 0.0
    return renda_mensal_desejada * 12 / taxa_retirada


def valor_futuro(valor_atual: float, anos: float, taxa_anual: float) -> float:
    """Valor futuro de um montante único, sem novos aportes."""
    return valor_atual * (1 + taxa_anual) ** anos


def projecao_patrimonio(
    valor_inicial: float, aporte_mensal: float, anos: int, taxa_anual: float
) -> list[tuple[int, float, float, float]]:
    """Projeção ano a ano com capitalização mensal dos aportes.

    Retorna lista de tuplas (ano, patrimonio_fim, aportes_no_ano, rendimentos_no_ano),
    com `ano` de 1 até `anos`.
    """
    r = taxa_anual / 12
    saldo = valor_inicial
    linhas: list[tuple[int, float, float, float]] = []
    for ano in range(1, int(anos) + 1):
        inicio = saldo
        aportes_ano = aporte_mensal * 12
        if r == 0:
            fim = inicio + aportes_ano
        else:
            fim = inicio * (1 + r) ** 12 + aporte_mensal * (((1 + r) ** 12 - 1) / r)
        rendimentos = fim - inicio - aportes_ano
        linhas.append((ano, fim, aportes_ano, rendimentos))
        saldo = fim
    return linhas


@dataclass
class ResultadoAposentadoria:
    renda_desejada_mensal: float
    montante_necessario: float
    patrimonio_atual: float
    valor_futuro_patrimonio: float
    falta_acumular: float
    aporte_mensal: float
    anos: int


def calcular_aposentadoria(
    renda_mensal_atual: float,
    perc_renda_desejada: float,
    idade_atual: int,
    idade_aposentadoria: int,
    patrimonio_atual: float,
    taxa_retirada: float,
    rentabilidade_real: float,
) -> ResultadoAposentadoria:
    """Consolida os números-chave da aposentadoria (o objetivo principal)."""
    anos = max(0, int(idade_aposentadoria) - int(idade_atual))
    renda_desejada = renda_mensal_atual * perc_renda_desejada
    montante = montante_aposentadoria(renda_desejada, taxa_retirada)
    vf = valor_futuro(patrimonio_atual, anos, rentabilidade_real)
    aporte = aporte_para_meta(montante, patrimonio_atual, anos, rentabilidade_real)
    return ResultadoAposentadoria(
        renda_desejada_mensal=renda_desejada,
        montante_necessario=montante,
        patrimonio_atual=patrimonio_atual,
        valor_futuro_patrimonio=vf,
        falta_acumular=max(0.0, montante - vf),
        aporte_mensal=aporte,
        anos=anos,
    )


# =========================================================== impostos (IR) ==
# Alíquota efetiva estimada de IR sobre os RENDIMENTOS, por classe, para
# horizonte longo (aposentadoria). Simplificação para planejamento.
IR_POR_CLASSE = {
    "Renda Fixa": 0.15,   # tabela regressiva: 15% acima de 2 anos
    "Ações": 0.15,        # 15% sobre o ganho na venda
    "FIIs": 0.20,         # 20% sobre ganho de capital (rendimento mensal é isento)
    "Exterior": 0.15,     # simplificação (varia conforme o veículo)
    "Previdência": 0.10,  # tabela regressiva: 10% acima de 10 anos
    "Caixa": 0.15,
}


def carga_tributaria_estimada(valor_por_classe: dict) -> float:
    """Alíquota efetiva média de IR sobre os rendimentos, ponderada pela
    alocação da carteira. Se não houver carteira, assume 15%."""
    total = sum(v for v in valor_por_classe.values() if v and v > 0)
    if total <= 0:
        return 0.15
    return sum(IR_POR_CLASSE.get(c, 0.15) * max(0.0, v)
               for c, v in valor_por_classe.items()) / total


def rentabilidade_liquida(taxa_bruta: float, ir_sobre_rendimentos: float) -> float:
    """Rentabilidade real líquida de IR, tratando o imposto como um 'drag'
    anual sobre o rendimento (estimativa, estilo come-cotas)."""
    return taxa_bruta * (1 - ir_sobre_rendimentos)


# ============================================ acumulação com aportes crescentes ==
def _fv_projecao(valor_inicial: float, aporte_inicial: float, anos: int,
                 taxa_anual: float, crescimento_real: float) -> float:
    """Valor futuro ao fim de `anos`, com aporte mensal que sobe
    `crescimento_real` ao ano (em termos reais)."""
    r = taxa_anual / 12
    saldo = valor_inicial
    aporte = aporte_inicial
    for _ano in range(int(anos)):
        for _mes in range(12):
            saldo = saldo * (1 + r) + aporte
        aporte *= (1 + crescimento_real)
    return saldo


def aporte_inicial_para_meta(meta: float, valor_atual: float, anos: int,
                             taxa_anual: float, crescimento_real: float = 0.0) -> float:
    """Aporte mensal INICIAL para atingir `meta`, quando os aportes crescem
    `crescimento_real` ao ano. Resolve numericamente (busca binária)."""
    if anos <= 0 or meta <= 0:
        return 0.0
    if crescimento_real == 0:
        return aporte_para_meta(meta, valor_atual, anos, taxa_anual)
    if _fv_projecao(valor_atual, 0.0, anos, taxa_anual, crescimento_real) >= meta:
        return 0.0  # o patrimônio atual já chega lá sozinho
    lo, hi = 0.0, meta  # hi generoso: aporte = meta cobre com folga
    for _ in range(100):
        mid = (lo + hi) / 2
        if _fv_projecao(valor_atual, mid, anos, taxa_anual, crescimento_real) < meta:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def projecao_crescente(valor_inicial: float, aporte_inicial: float, anos: int,
                       taxa_anual: float, crescimento_real: float = 0.0) -> list:
    """Projeção ano a ano com aportes crescentes. Retorna
    (ano, patrimonio_fim, aportes_no_ano, rendimentos_no_ano)."""
    r = taxa_anual / 12
    saldo = valor_inicial
    aporte = aporte_inicial
    linhas = []
    for ano in range(1, int(anos) + 1):
        inicio = saldo
        aportes_ano = aporte * 12
        for _mes in range(12):
            saldo = saldo * (1 + r) + aporte
        rendimentos = saldo - inicio - aportes_ano
        linhas.append((ano, saldo, aportes_ano, rendimentos))
        aporte *= (1 + crescimento_real)
    return linhas


def para_nominal(valor_real: float, anos: float, inflacao: float) -> float:
    """Converte um valor em moeda de hoje para reais nominais daqui a `anos`."""
    return valor_real * (1 + inflacao) ** anos


# =============================================== fase de saque (retiradas) ==
def simular_retiradas(montante: float, retirada_mensal: float, taxa_real_anual: float,
                      anos_max: int = 50) -> list:
    """Evolução ano a ano na aposentadoria, sacando `retirada_mensal` por mês.
    Retorna lista (ano, saldo_fim). Para quando o saldo zera ou atinge anos_max."""
    r = taxa_real_anual / 12
    saldo = montante
    linhas = []
    for ano in range(1, int(anos_max) + 1):
        for _mes in range(12):
            saldo = saldo * (1 + r) - retirada_mensal
            if saldo <= 0:
                saldo = 0.0
                break
        linhas.append((ano, max(0.0, saldo)))
        if saldo <= 0:
            break
    return linhas


def anos_ate_esgotar(montante: float, retirada_mensal: float, taxa_real_anual: float,
                     anos_max: int = 60):
    """Quantos anos o patrimônio dura sacando `retirada_mensal`. Retorna None se
    não esgotar dentro de `anos_max` (renda praticamente perpétua)."""
    if retirada_mensal <= 0:
        return None
    linhas = simular_retiradas(montante, retirada_mensal, taxa_real_anual, anos_max)
    if linhas and linhas[-1][1] > 0:
        return None
    return len(linhas)
