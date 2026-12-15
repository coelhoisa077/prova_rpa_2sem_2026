import csv
from pathlib import Path
from .normalizacao import normalizar_valor, cnpj_valido, normalizar_data

def limpar_valor(texto: str):
    t = texto.replace("R$", "").replace(" ", "").strip()
    if t == "":
        return None
    try:
        if "," in t:
            t = t.replace(".", "").replace(",", ".")
        return float(t)
    except:
        return None

def validar_cnpj(cnpj: str) -> bool:
    dig = "".join(c for c in cnpj if c.isdigit())
    if len(dig) != 14 or len(set(dig)) == 1:
        return False
    pesos1 = [5,4,3,2,9,8,7,6,5,4,3,2]
    soma = sum(int(dig[i]) * pesos1[i] for i in range(12))
    r = soma % 11
    d1 = 0 if r < 2 else 11 - r
    if int(dig[12]) != d1:
        return False
    pesos2 = [6,5,4,3,2,9,8,7,6,5,4,3,2]
    soma = sum(int(dig[i]) * pesos2[i] for i in range(13))
    r = soma % 11
    d2 = 0 if r < 2 else 11 - r
    return int(dig[13]) == d2

def formatar_cnpj(cnpj: str) -> str:
    d = "".join(c for c in cnpj if c.isdigit())
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"

def decidir_status(valor, cnpj, categorias, alcada, limite_marketing):
    if valor is None or valor <= 0:
        return "ERRO_CRITICO"
    if not cnpj_valido(cnpj):
        return "REJEITADO_CADASTRO"
    if valor > alcada:
        return "AUDITORIA"
    dig = "".join(c for c in cnpj if c.isdigit())
    categoria = categorias.get(dig, "")
    if categoria.lower() == "marketing" and valor > limite_marketing:
        return "AUDITORIA"
    return "APROVADO"

def processar_linhas(nome_lote, linhas, categorias, alcada, limite_marketing):
    resultados = []
    parou = False
    for linha in linhas:
        if parou:
            resultados.append({
                "id_pagamento": linha.get("id_pagamento", ""),
                "cnpj_fornecedor": linha.get("cnpj_fornecedor", ""),
                "valor": "",
                "vencimento": "",
                "status": "NAO_PROCESSADO"
            })
            continue

        valor = limpar_valor(linha.get("valor", ""))
        cnpj = linha.get("cnpj_fornecedor", "").strip()
        venc = normalizar_data(linha.get("vencimento", ""))

        status = decidir_status(
            valor, cnpj, categorias, alcada, limite_marketing
        )

        resultados.append({
            "id_pagamento": linha.get("id_pagamento", ""),
            "cnpj_fornecedor": cnpj,
            "valor": "" if valor is None else str(valor),
            "vencimento": venc or "",
            "status": status
        })

        if status == "ERRO_CRITICO":
            parou = True

    return resultados

def processar_lote(config) -> bool:
    base = Path(__file__).resolve().parent.parent
    pasta_lotes = base.parent / "dados" / "lotes"
    saida = base / "saida" / "lote_resultado.csv"
    saida.parent.mkdir(parents=True, exist_ok=True)

    cat_por_cnpj = {}
    try:
        import openpyxl
        wb = openpyxl.load_workbook(base.parent / "dados" / "fornecedores.xlsx")
        ws = wb.active
        cab = [str(c.value).strip().lower() for c in next(ws.iter_rows(min_row=1, max_row=1))]
        i_cnpj = cab.index("cnpj") if "cnpj" in cab else 0
        i_cat = cab.index("categoria") if "categoria" in cab else 1
        for linha in ws.iter_rows(min_row=2, values_only=True):
            if linha[i_cnpj]:
                dig = "".join(c for c in str(linha[i_cnpj]) if c.isdigit())
                cat_por_cnpj[dig] = str(linha[i_cat]).strip()
    except Exception as e:
        print("Aviso fornecedores:", e)

    resultados = []
    for caminho in sorted(pasta_lotes.glob("lote_*.csv")):
        nome_lote = caminho.stem
        try:
            with open(caminho, encoding="utf-8", newline="") as f:
                leitor = csv.DictReader(f, delimiter=";")
                linhas = list(leitor)
        except Exception as e:
            print(f"ERROR lote {nome_lote}: {e}")
            continue

        # Usa a função corrigida que você mandou
        res_lote = processar_linhas(nome_lote, linhas, cat_por_cnpj, config.limite_alcada, config.limite_marketing)

        for r in res_lote:
            # Formata para o CSV final
            if r["status"] == "NAO_PROCESSADO":
                resultados.append([nome_lote, r["id_pagamento"], "", "", "", "NAO_PROCESSADO"])
            elif r["status"] == "ERRO_CRITICO":
                resultados.append([nome_lote, r["id_pagamento"], "", "", "", "ERRO_CRITICO"])
            elif r["status"] == "REJEITADO_CADASTRO":
                valor_fmt = ""
                try:
                    valor_fmt = f"{float(r['valor']):.2f}"
                except:
                    pass
                resultados.append([nome_lote, r["id_pagamento"], r["cnpj_fornecedor"], valor_fmt, r["vencimento"], "REJEITADO_CADASTRO"])
            else:
                valor_fmt = ""
                try:
                    valor_fmt = f"{float(r['valor']):.2f}"
                except:
                    pass
                resultados.append([nome_lote, r["id_pagamento"], formatar_cnpj(r["cnpj_fornecedor"]), valor_fmt, r["vencimento"], r["status"]])

    with open(saida, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["lote","id_pagamento","cnpj","valor","vencimento","status"])
        w.writerows(resultados)
    print(f"Lote pronto: {saida} - {len(resultados)} linhas")
    return True