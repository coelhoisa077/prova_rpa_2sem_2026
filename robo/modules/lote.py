"""Processamento dos lotes de pagamento (aulas 02 e 04)."""
import csv
import logging
from decimal import Decimal
from pathlib import Path

from config.settings import Config
from modules import normalizacao as norm
from modules.cadastro import carregar_categorias

log = logging.getLogger(__name__)

LOTES = ("lote_01", "lote_02", "lote_03")
COLUNAS = ("lote", "id_pagamento", "cnpj", "valor", "vencimento", "status")
ENTRADA = {"id_pagamento", "cnpj_fornecedor", "valor", "vencimento"}


def decidir_status(
    valor: Decimal | None,
    cnpj: str,
    categorias: dict[str, str],
    limite_alcada: float,
    limite_marketing: float,
) -> str:
    """Aplica as regras na ordem do enunciado."""
    if valor is None or valor <= 0:
        return "ERRO_CRITICO"
    if not norm.cnpj_valido(cnpj):
        return "REJEITADO_CADASTRO"
    if valor > Decimal(str(limite_alcada)):
        return "AUDITORIA"
    categoria = categorias.get(norm.limpar_cnpj(cnpj), "")
    if categoria.lower() == "marketing" and valor > Decimal(str(limite_marketing)):
        return "AUDITORIA"
    return "APROVADO"


def _montar_registro(lote: str, linha: dict[str, str], status: str) -> dict[str, str]:
    registro = dict.fromkeys(COLUNAS, "")
    registro.update(lote=lote, id_pagamento=linha["id_pagamento"], status=status)
    if status in ("ERRO_CRITICO", "NAO_PROCESSADO"):
        return registro
    cnpj = linha["cnpj_fornecedor"]
    data = norm.normalizar_data(linha["vencimento"])
    if data is None:
        log.warning("%s %s: vencimento inválido, mantido o original",
                    lote, linha["id_pagamento"])
    registro["cnpj"] = norm.mascarar_cnpj(cnpj) if norm.cnpj_valido(cnpj) else cnpj
    registro["valor"] = f"{norm.normalizar_valor(linha['valor']):.2f}"
    registro["vencimento"] = data or linha["vencimento"]
    return registro


def processar_linhas(
    lote: str,
    linhas: list[dict[str, str]],
    categorias: dict[str, str],
    limite_alcada: float,
    limite_marketing: float,
) -> list[dict[str, str]]:
    resultado = []
    for indice, linha in enumerate(linhas):
        status = decidir_status(
            norm.normalizar_valor(linha["valor"]), linha["cnpj_fornecedor"],
            categorias, limite_alcada, limite_marketing,
        )
        resultado.append(_montar_registro(lote, linha, status))
        log.info("%s %s: %s", lote, linha["id_pagamento"], status)
        if status in ("AUDITORIA", "REJEITADO_CADASTRO"):
            log.warning("%s %s requer atenção: %s", lote, linha["id_pagamento"], status)
        if status == "ERRO_CRITICO":
            log.error("%s interrompido por valor inválido", lote)
            for resto in linhas[indice + 1:]:
                resultado.append(_montar_registro(lote, resto, "NAO_PROCESSADO"))
                log.info("%s %s: NAO_PROCESSADO", lote, resto["id_pagamento"])
            break
    return resultado


def ler_lote(caminho: Path) -> list[dict[str, str]]:
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=";")
        linhas = [
            {(k or "").strip(): (v or "").strip()
             for k, v in linha.items() if k is not None}
            for linha in leitor
        ]
        nomes = {(n or "").strip() for n in leitor.fieldnames or []}
    if not ENTRADA <= nomes:
        raise ValueError(f"colunas ausentes: {sorted(ENTRADA - nomes)}")
    return linhas


def processar_lotes(config: Config) -> bool:
    """Gera lote_resultado.csv. Devolve False se algum arquivo falhou."""
    destino = config.saida_dir / "lote_resultado.csv"
    # evita que o ERP desktop use o resultado de uma execução anterior
    destino.unlink(missing_ok=True)
    try:
        categorias = carregar_categorias(config.dados_dir / "fornecedores.xlsx")
    except Exception as erro:  # arquivo ilegível pode falhar de várias formas
        log.error("Cadastro ilegível, lotes não processados: %s", erro)
        return False

    sucesso = True
    resultado: list[dict[str, str]] = []
    for lote in LOTES:
        try:
            linhas = ler_lote(config.dados_dir / "lotes" / f"{lote}.csv")
            resultado += processar_linhas(
                lote, linhas, categorias,
                config.limite_alcada, config.limite_marketing,
            )
        except (OSError, UnicodeError, csv.Error, ValueError) as erro:
            log.error("Falha no %s: %s", lote, erro)
            sucesso = False
        finally:
            log.info("Fim da tentativa de leitura do %s", lote)

    config.saida_dir.mkdir(parents=True, exist_ok=True)
    with destino.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(resultado)
    log.info("%d registros gravados em %s", len(resultado), destino.name)
    return sucesso
