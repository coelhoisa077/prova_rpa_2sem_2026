from decimal import Decimal

import pytest

from modules.lote import decidir_status, processar_linhas
from modules.normalizacao import cnpj_valido, normalizar_data, normalizar_valor

CNPJ = "11.222.333/0001-81"
MKT = {"11222333000181": "Marketing"}


@pytest.mark.parametrize("texto,esperado", [
    ("1.250,00", "1250.00"), ("R$ 12.500,00", "12500.00"),
    (" 830.40 ", "830.40"), ("450,9", "450.9"),
])
def test_valor_valido(texto, esperado):
    assert normalizar_valor(texto) == Decimal(esperado)


@pytest.mark.parametrize("texto", ["", "abc", "R$", "1,2,3", "nan", "1e5"])
def test_valor_invalido(texto):
    assert normalizar_valor(texto) is None


@pytest.mark.parametrize("texto", [CNPJ, "11222333000181"])
def test_cnpj_valido(texto):
    assert cnpj_valido(texto)


@pytest.mark.parametrize("texto", ["", "11222333000182", "1122233300018", "abc"])
def test_cnpj_invalido(texto):
    assert not cnpj_valido(texto)


def test_data_valida():
    assert normalizar_data("2026-03-05") == "05/03/2026"
    assert normalizar_data(" 05/03/2026 ") == "05/03/2026"


@pytest.mark.parametrize("texto", ["", "31/02/2026", "05-03-2026"])
def test_data_invalida(texto):
    assert normalizar_data(texto) is None


@pytest.mark.parametrize("valor,cnpj,categorias,alcada,esperado", [
    (None, CNPJ, {}, 10000, "ERRO_CRITICO"),
    (Decimal(0), CNPJ, {}, 10000, "ERRO_CRITICO"),
    (Decimal(-1), CNPJ, {}, 10000, "ERRO_CRITICO"),
    (Decimal(10), "123", {}, 10000, "REJEITADO_CADASTRO"),
    (Decimal(10000), CNPJ, {}, 10000, "APROVADO"),
    (Decimal("10000.01"), CNPJ, {}, 10000, "AUDITORIA"),
    (Decimal("10000.01"), CNPJ, {}, 20000, "APROVADO"),
    (Decimal(6000), CNPJ, MKT, 10000, "AUDITORIA"),
    (Decimal(5000), CNPJ, MKT, 10000, "APROVADO"),
    (Decimal(6000), CNPJ, {}, 10000, "APROVADO"),
])
def test_status(valor, cnpj, categorias, alcada, esperado):
    assert decidir_status(valor, cnpj, categorias, alcada, 5000) == esperado


def test_erro_critico_interrompe_o_lote():
    linhas = [
        {"id_pagamento": str(i), "cnpj_fornecedor": CNPJ,
         "valor": v, "vencimento": "2026-01-10"}
        for i, v in enumerate(["100,00", "", "100,00"])
    ]
    resultado = processar_linhas("lote_01", linhas, {}, 10000, 5000)
    assert [r["status"] for r in resultado] == [
        "APROVADO", "ERRO_CRITICO", "NAO_PROCESSADO"]
    assert resultado[2]["valor"] == ""
