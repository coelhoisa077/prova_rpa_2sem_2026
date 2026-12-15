import csv
import logging
import re
import time
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from robo.config.settings import Config

log = logging.getLogger(__name__)

def _parse_preco(texto: str) -> float:
    limpo = texto.replace("R$", "").strip()
    limpo = limpo.replace(".", "").replace(",", ".")
    return float(limpo)

def processar_catalogo(config: Config) -> bool:
    base = config.catalogo_url
    origem = urlparse(base)
    robots_url = f"{origem.scheme}://{origem.netloc}/robots.txt"
    rp = RobotFileParser()
    rp.set_url(robots_url)
    try:
        rp.read()
    except Exception as erro:
        log.error("Falha ao ler robots.txt: %s", erro)
        return False
    user_agent = f"ContaFacilBot/1.0 (RA {config.ra})"
    headers = {"User-Agent": user_agent}
    delay = rp.crawl_delay(user_agent) or rp.crawl_delay("*") or 0
    produtos = []
    url = base
    while url:
        if not rp.can_fetch(user_agent, url):
            log.error("Acesso proibido pelo robots.txt: %s", url)
            break
        if delay:
            time.sleep(delay)
        try:
            resp = requests.get(url, headers=headers, timeout=config.timeout_segundos)
        except Exception as erro:
            log.error("Falha ao buscar catalogo %s: %s", url, erro)
            return False
        if resp.status_code != 200:
            log.error("Catalogo status %s em %s", resp.status_code, url)
            return False
        soup = BeautifulSoup(resp.text, "html.parser")
        for card in soup.select("article.produto-card"):
            sku_el = card.select_one("span.sku")
            sku = sku_el.get_text(strip=True) if sku_el else card.get("data-sku", "").strip()
            nome_el = card.select_one("h3.produto-nome")
            nome = re.sub(r"\s+", " ", nome_el.get_text()).strip() if nome_el else ""
            forn_el = card.select_one("span.fornecedor")
            fornecedor = forn_el.get_text(strip=True) if forn_el else ""
            promo_el = card.select_one("span.preco--promocional")
            if promo_el:
                preco = _parse_preco(promo_el.get_text())
                em_promocao = "sim"
            else:
                reg_el = card.select_one("span.preco--regular")
                preco = _parse_preco(reg_el.get_text()) if reg_el else 0.0
                em_promocao = "nao"
            produtos.append({"sku": sku, "nome": nome, "fornecedor": fornecedor, "preco": preco, "em_promocao": em_promocao})
            log.info("Catalogo: %s processado", sku)
        prox = soup.select_one("a.proxima")
        if prox and prox.get("href"):
            url = urljoin(url, prox["href"])
        else:
            url = None
    produtos.sort(key=lambda p: p["sku"])
    saida = config.saida_dir / "catalogo.csv"
    saida.parent.mkdir(parents=True, exist_ok=True)
    with open(saida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["sku", "nome", "fornecedor", "preco", "em_promocao"])
        w.writeheader()
        for p in produtos:
            w.writerow({"sku": p["sku"], "nome": p["nome"], "fornecedor": p["fornecedor"], "preco": f"{p['preco']:.2f}", "em_promocao": p["em_promocao"]})
    print(f"Catalogo: {len(produtos)} produtos salvos em {saida}")
    return True