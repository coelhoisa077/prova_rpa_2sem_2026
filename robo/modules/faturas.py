"""Faturas: lê PDFs, cruza com fornecedores e gera o relatório Excel."""
import re
import asyncio
from pathlib import Path
from collections import Counter

import pandas as pd
import pymupdf
import requests

# ---------- Leitura ----------

def ler_fatura(caminho: Path) -> str:
    """Lê um PDF e devolve todo o texto."""
    doc = pymupdf.open(str(caminho))
    texto = ""
    for pagina in doc:
        texto += pagina.get_text() + "\n"
    doc.close()
    return texto

# ---------- Helpers ----------

def so_digitos(valor: str) -> str:
    return re.sub(r"\D", "", str(valor or ""))

def formatar_documento(documento: str) -> str:
    """CNPJ com máscara, ou NIF com 9 dígitos."""
    digitos = so_digitos(documento)
    if len(digitos) == 14:
        return f"{digitos[0:2]}.{digitos[2:5]}.{digitos[5:8]}/{digitos[8:12]}-{digitos[12:14]}"
    return digitos

def normalizar_data(data: str) -> str:
    """aaaa-mm-dd -> dd/mm/aaaa. Se já está dd/mm/aaaa, mantém."""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", data.strip())
    if m:
        return f"{m.group(3)}/{m.group(2)}/{m.group(1)}"
    return data.strip()

def data_para_comparar(data: str) -> str:
    """dd/mm/aaaa -> aaaa-mm-dd, para comparar datas."""
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})", data.strip())
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return data.strip()

def parse_valor(texto: str, moeda: str) -> float:
    """
    BRL: 1.500,00 -> 1500.00 (ponto milhar, vírgula decimal)
    USD/EUR: 1,200.00 -> 1200.00 (vírgula milhar, ponto decimal)
    """
    t = texto.strip()
    t = re.sub(r"(?i)R\$|USD|EUR|BRL|Total:?", "", t).strip()
    if moeda in ("USD", "EUR"):
        # 1,200.00 -> tira a vírgula
        t = t.replace(",", "")
    else:
        # 1.500,00 -> tira ponto, troca vírgula por ponto
        if "," in t:
            t = t.replace(".", "").replace(",", ".")
    return float(t)

# ---------- Extração com Regex ----------

def extrair_campos(texto: str) -> dict:
    campos: dict = {}

    m = re.search(r"NF-\d{4}-\d{4}", texto)
    if m:
        campos["numero"] = m.group(0)

    # CNPJ com máscara, sem máscara, ou NIF estrangeiro
    m = re.search(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", texto)
    if not m:
        m = re.search(r"\b\d{14}\b", texto)
    if m:
        campos["documento"] = m.group(0)
    else:
        m = re.search(r"NIF[:\s]*(\d{9})", texto, re.IGNORECASE)
        if m:
            campos["documento"] = m.group(1)

    m = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", texto)
    if m:
        campos["email_contato"] = m.group(0)

    m = re.search(r"[Ee]miss[aã]o[:\s]*(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})", texto)
    if m:
        campos["emissao"] = normalizar_data(m.group(1))

    m = re.search(r"[Vv]encimento[:\s]*(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})", texto)
    if m:
        campos["vencimento"] = normalizar_data(m.group(1))

    # Valor: R$ 1.500,00 | Total: 1500.00 | Total: USD 1,200.00
    m = re.search(r"(?:R\$\s*[\d\.,]+|Total:\s*(?:USD|EUR|BRL)?\s*[\d\.,]+)", texto, re.IGNORECASE)
    if m:
        bruto = m.group(0)
        if "USD" in bruto.upper():
            campos["moeda_pdf"] = "USD"
        elif "EUR" in bruto.upper():
            campos["moeda_pdf"] = "EUR"
        else:
            campos["moeda_pdf"] = "BRL"
        campos["valor_original"] = parse_valor(bruto, campos["moeda_pdf"])

    return campos

# ---------- Cotação ----------

def get_cotacao(moeda: str, config) -> float:
    """Busca cotação na API. BRL = 1. Se falhar, retorna 1 e avisa."""
    if moeda == "BRL":
        return 1.0
    url = f"{config.api_cotacao_url}/{moeda}-BRL"
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        dados = resp.json()
        # Formato AwesomeAPI: {"USDBRL": {"bid": "5.12"}}
        chave = f"{moeda}BRL"
        if chave in dados:
            return float(dados[chave]["bid"])
        if "bid" in dados:
            return float(dados["bid"])
    except Exception as e:
        raise RuntimeError(f"Falha ao buscar cotacao {moeda}: {e}") from e

    raise RuntimeError(f"Cotacao {moeda}")


async def buscar_cotacoes(config):
    usd, eur = await asyncio.gather(
        asyncio.to_thread(get_cotacao, "USD", config),
        asyncio.to_thread(get_cotacao, "EUR", config)
    )

    return {
        "USD": usd,
        "EUR": eur,
        "BRL": 1.0
    }

# ---------- Processo principal ----------

async def processar_faturas(config) -> Path:
    # 1. Acha as pastas
    pasta_faturas = None
    for cand in [config.dados_dir / "faturas",
                config.dados_dir / "entrada" / "faturas",
                Path("dados/faturas"),
                Path("robo/dados/faturas")]:
        if cand.exists():
            pasta_faturas = cand
            break
    if pasta_faturas is None:
        raise FileNotFoundError("Pasta de faturas não encontrada")

    forn_path = None
    for cand in [config.dados_dir / "fornecedores.xlsx",
                Path("dados/fornecedores.xlsx"),
                Path("robo/dados/fornecedores.xlsx")]:
        if cand.exists():
            forn_path = cand
            break

    # 2. Carrega fornecedores
    df_forn = pd.read_excel(forn_path)
    df_forn["doc_limpo"] = df_forn["documento"].astype(str).apply(so_digitos)
    mapa_forn = {row["doc_limpo"]: row for _, row in df_forn.iterrows()}

    # 3. Cotações em paralelo (uma vez só)
    cotacoes = await buscar_cotacoes(config)

    print(f"Cotações: USD={cotacoes['USD']} EUR={cotacoes['EUR']}")


    # 4. Lê cada PDF
    faturas: list[dict] = []
    pendencias: list[dict] = []

    for pdf in sorted(pasta_faturas.glob("*.pdf")):
        try:
            texto = ler_fatura(pdf)
        except Exception:
            pendencias.append({"arquivo": pdf.name, "motivo": "ARQUIVO_ILEGIVEL"})
            continue

        campos = extrair_campos(texto)
        obrigatorios = ["numero", "documento", "emissao", "vencimento", "valor_original", "email_contato"]
        faltando = [c for c in obrigatorios if c not in campos]
        if faltando:
            pendencias.append({"arquivo": pdf.name, "motivo": f"CAMPO_AUSENTE:{faltando[0]}"})
            continue

        doc_limpo = so_digitos(campos["documento"])
        if doc_limpo not in mapa_forn:
            pendencias.append({"arquivo": pdf.name, "motivo": "FORNECEDOR_NAO_CADASTRADO"})
            continue

        forn = mapa_forn[doc_limpo]
        moeda = str(forn["moeda"]).upper().strip()
        cotacao = cotacoes.get(moeda, 1.0)
        valor_brl = round(float(campos["valor_original"]) * cotacao, 2)

        faturas.append({
            "arquivo": pdf.name,
            "numero": campos["numero"],
            "documento": formatar_documento(campos["documento"]),
            "razao_social": forn["razao_social"],
            "categoria": forn["categoria"],
            "emissao": campos["emissao"],
            "vencimento": campos["vencimento"],
            "moeda": moeda,
            "valor_original": float(campos["valor_original"]),
            "cotacao": cotacao,
            "valor_brl": valor_brl,
            "email_contato": campos["email_contato"],
        })

    faturas = sorted(faturas, key=lambda x: x["numero"])
    pendencias = sorted(pendencias, key=lambda x: x["arquivo"])

    # 5. Resumo por fornecedor
    resumo: dict[str, dict] = {}
    for f in faturas:
        rs = f["razao_social"]
        if rs not in resumo:
            resumo[rs] = {"razao_social": rs, "qtd_faturas": 0, "total_brl": 0.0}
        resumo[rs]["qtd_faturas"] += 1
        resumo[rs]["total_brl"] = round(resumo[rs]["total_brl"] + f["valor_brl"], 2)
    resumo_list = sorted(resumo.values(), key=lambda x: x["total_brl"], reverse=True)

    # 6. Anomalias (só quem foi lido, continua em faturas)
    anomalias: list[dict] = []
    contagem = Counter([f["numero"] for f in faturas])
    for f in faturas:
        if contagem[f["numero"]] > 1:
            anomalias.append({
                "arquivo": f["arquivo"], "tipo": "NUMERO_DUPLICADO",
                "detalhe": f"Numero {f['numero']} aparece {contagem[f['numero']]} vezes"})
        if data_para_comparar(f["vencimento"]) < data_para_comparar(f["emissao"]):
            anomalias.append({
                "arquivo": f["arquivo"], "tipo": "VENCIMENTO_ANTES_EMISSAO",
                "detalhe": f"Vencimento {f['vencimento']} antes da emissao {f['emissao']}"})
        if f["valor_brl"] > float(config.limite_alcada):
            anomalias.append({
                "arquivo": f["arquivo"], "tipo": "VALOR_ACIMA_ALCADA",
                "detalhe": f"Valor BRL {f['valor_brl']:.2f} acima de {float(config.limite_alcada):.2f}"})
    anomalias = sorted(anomalias, key=lambda x: (x["arquivo"], x["tipo"]))

    # 7. Salva Excel com 4 abas
    saida = Path(config.saida_dir)
    saida.mkdir(parents=True, exist_ok=True)
    caminho_excel = saida / "relatorio_faturas.xlsx"

    with pd.ExcelWriter(caminho_excel, engine="openpyxl") as writer:
        pd.DataFrame(faturas, columns=["arquivo", "numero", "documento", "razao_social", "categoria", "emissao", "vencimento", "moeda", "valor_original", "cotacao", "valor_brl", "email_contato"]).to_excel(writer, sheet_name="faturas", index=False)
        pd.DataFrame(pendencias, columns=["arquivo", "motivo"]).to_excel(writer, sheet_name="pendencias", index=False)
        pd.DataFrame(resumo_list, columns=["razao_social", "qtd_faturas", "total_brl"]).to_excel(writer, sheet_name="resumo_fornecedor", index=False)
        pd.DataFrame(anomalias, columns=["arquivo", "tipo", "detalhe"]).to_excel(writer, sheet_name="anomalias", index=False)

        print(f"Excel salvo em {caminho_excel}")
    print(f"Faturas: {len(faturas)} | Pendencias: {len(pendencias)} | Anomalias: {len(anomalias)}")

    # Envia as faturas para o ERP
    from robo.modules.erp import processar_lista

    resultados_erp = processar_lista(faturas, config)

    sucessos = sum(1 for r in resultados_erp if r.get("ok"))
    print(f"ERP: {sucessos} de {len(faturas)} faturas lançadas.")

    return caminho_excel