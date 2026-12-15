from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pyautogui

# Caminho do ERP que a gente NÃO pode mexer
ERP = Path(__file__).resolve().parents[2] / "sistema" / "erp_desktop.py"

def abrir_erp():
    """Abre a janelinha do ERP e espera ela aparecer."""
    proc = subprocess.Popen([sys.executable, str(ERP)])
    time.sleep(2)
    return proc

def digitar_pagamento(id_pagamento, cnpj, valor, vencimento):
    """Digita 1 pagamento na ordem do TAB. Sem TAB no começo!"""
    # Já começa no campo ID!
    pyautogui.typewrite(id_pagamento, interval=0.05)
    pyautogui.press("tab")
    pyautogui.typewrite(cnpj, interval=0.05)
    pyautogui.press("tab")
    pyautogui.typewrite(valor, interval=0.05)
    pyautogui.press("tab")
    pyautogui.typewrite(vencimento, interval=0.05)
    pyautogui.press("enter")
    time.sleep(1)

def processar_lista(lista):
    """Recebe uma lista e digita um por um."""
    proc = abrir_erp()
    try:
        for item in lista:
            digitar_pagamento(
                item["id_pagamento"],
                item["cnpj"],
                item["valor"],
                item["vencimento"],
            )
            # Se abrir janelinha de erro, fecha com ENTER
            time.sleep(0.5)
            pyautogui.press("enter")
            time.sleep(0.5)
    finally:
        proc.terminate()

if __name__ == "__main__":
    teste = [{
        "id_pagamento": "PG-0002",
        "cnpj": "12.345.678/0001-90",
        "valor": "1234,56",
        "vencimento": "20/12/2026",
    }]
    processar_lista(teste)