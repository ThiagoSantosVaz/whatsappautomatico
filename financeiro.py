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
