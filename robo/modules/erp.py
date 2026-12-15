
"""Integração com a API REST do ERP."""
import time
from typing import Any, Dict, List

import requests

BASE_URL = "http://localhost:8000"

_headers = {
    "Content-Type": "application/json",
    "X-Cliente": "rpa-prova",
}


def _post(
    path: str,
    payload: Dict[str, Any],
    token: str,
    timeout: int = 10,
    max_retries: int = 5,
) -> Dict[str, Any]:
    """Envia dados ao ERP, repetindo tentativas em erros temporários."""

    headers = {
        **_headers,
        "Authorization": f"Bearer {token}",
    }

    for tentativa in range(1, max_retries + 1):
        try:
            resp = requests.post(
                f"{BASE_URL}{path}",
                json=payload,
                headers=headers,
                timeout=timeout,
            )

            try:
                data = resp.json()
            except ValueError:
                data = {"resposta": resp.text}

            if resp.status_code == 503 and tentativa < max_retries:
                time.sleep(1)
                continue

            return {
                "ok": resp.status_code < 400,
                "status": resp.status_code,
                "data": data,
            }

        except requests.RequestException as e:
            if tentativa == max_retries:
                return {"ok": False, "erro": str(e)}

            time.sleep(1)

    return {"ok": False, "erro": "Número máximo de tentativas atingido"}


def lancar_fatura(fatura: dict, config) -> dict:
    """Prepara e envia uma fatura ao ERP."""

    payload = {
        "numero": fatura.get("numero"),
        "documento": fatura.get("documento"),
        "vencimento": fatura.get("vencimento"),
        "valor_brl": float(fatura.get("valor_brl", 0)),
        "fornecedor": fatura.get("razao_social"),
    }

    campos_obrigatorios = (
        "numero",
        "documento",
        "vencimento",
    )

    faltando = [
        campo for campo in campos_obrigatorios
        if not payload.get(campo)
    ]

    if faltando:
        return {
            "ok": False,
            "erro": f"Campos ausentes: {', '.join(faltando)}",
        }

    return _post(
        "/api/erp/lancamentos",
        payload,
        token=config.api_erp_token,
        max_retries=config.max_retries,
    )


def processar_lista(
    faturas: List[dict],
    config,
) -> List[dict]:
    """Processa uma lista de faturas no ERP."""

    resultados = []

    for fatura in faturas:
        resultado = lancar_fatura(fatura, config)
        resultados.append(resultado)

    return resultados
