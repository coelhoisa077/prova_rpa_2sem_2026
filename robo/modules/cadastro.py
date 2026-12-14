"""Leitura do cadastro de fornecedores (dados/fornecedores.xlsx)."""
from pathlib import Path

from openpyxl import load_workbook

from modules.normalizacao import limpar_cnpj


def _coluna(cabecalho: list[str], *candidatos: str) -> int:
    for indice, nome in enumerate(cabecalho):
        if any(c in nome for c in candidatos):
            return indice
    raise ValueError(f"cadastro sem coluna {candidatos}; colunas lidas: {cabecalho}")


def carregar_categorias(caminho: Path) -> dict[str, str]:
    """Devolve {cnpj só com dígitos: categoria}."""
    with caminho.open("rb") as arquivo:
        planilha = load_workbook(arquivo, read_only=True, data_only=True).active
        linhas = planilha.iter_rows(values_only=True)
        cabecalho = [str(c or "").strip().lower() for c in next(linhas, ())]
        col_doc = _coluna(cabecalho, "cnpj", "documento")
        col_cat = _coluna(cabecalho, "categoria")
        categorias = {}
        for linha in linhas:
            documento = linha[col_doc]
            if documento is None:
                continue
            # célula numérica perde os zeros à esquerda
            if isinstance(documento, (int, float)):
                documento = f"{int(documento):014d}"
            categorias[limpar_cnpj(str(documento))] = str(linha[col_cat] or "").strip()
    return categorias
