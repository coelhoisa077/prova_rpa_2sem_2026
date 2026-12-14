"""Funções puras de limpeza e validação dos campos."""
import re
from datetime import datetime
from decimal import Decimal

PESOS_DV1 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
PESOS_DV2 = (6,) + PESOS_DV1


def normalizar_valor(texto: str) -> Decimal | None:
    """Converte '1.250,00', 'R$ 12.500,00', '830.40' ou '450,9'. None se inválido."""
    limpo = re.sub(r"R\$|\s", "", texto or "")
    if "," in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    if not re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", limpo):
        return None
    return Decimal(limpo)


def _digito(numeros: str, pesos: tuple[int, ...]) -> str:
    resto = sum(int(n) * p for n, p in zip(numeros, pesos)) % 11
    return "0" if resto < 2 else str(11 - resto)


def limpar_cnpj(texto: str) -> str:
    return re.sub(r"[.\-/\s]", "", texto or "")


def cnpj_valido(texto: str) -> bool:
    cnpj = limpar_cnpj(texto)
    if not re.fullmatch(r"[0-9]{14}", cnpj):
        return False
    dv1 = _digito(cnpj[:12], PESOS_DV1)
    dv2 = _digito(cnpj[:12] + dv1, PESOS_DV2)
    return cnpj[12:] == dv1 + dv2


def mascarar_cnpj(texto: str) -> str:
    c = limpar_cnpj(texto)
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"


def normalizar_data(texto: str) -> str | None:
    """Aceita dd/mm/aaaa ou aaaa-mm-dd e devolve dd/mm/aaaa. None se inválida."""
    limpo = (texto or "").strip()
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(limpo, formato).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return None
