"""Configuração tipada, lida do ambiente e de robo/.env (o ambiente tem prioridade)."""
import os
from dataclasses import dataclass, fields
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent


class ErroConfiguracao(ValueError):
    """Variável de ambiente com valor inválido."""


@dataclass(frozen=True)
class Config:
    bot_name: str
    ra: str
    max_retries: int
    timeout_segundos: float
    modo_producao: bool
    limite_alcada: float
    limite_marketing: float
    portal_url: str
    portal_usuario: str
    portal_senha: str
    catalogo_url: str
    api_cotacao_url: str
    api_erp_url: str
    api_erp_token: str
    smtp_host: str
    smtp_porta: int
    smtp_tls: bool
    smtp_usuario: str
    smtp_senha: str
    email_remetente: str
    email_destinatario: str
    dados_dir: Path
    saida_dir: Path
    estado_dir: Path


# Credenciais não têm padrão: precisam vir do ambiente ou do .env.
PADROES: dict[str, str] = {
    "bot_name": "ContaFacilBot",
    "max_retries": "5",
    "timeout_segundos": "10",
    "modo_producao": "false",
    "limite_alcada": "10000.00",
    "limite_marketing": "5000.00",
    "portal_url": "http://localhost:8000/portal/login.html",
    "catalogo_url": "http://localhost:8000/catalogo/",
    "api_cotacao_url": "http://localhost:8000/api/cotacao",
    "api_erp_url": "http://localhost:8000/api/erp/lancamentos",
    "smtp_host": "localhost",
    "smtp_porta": "1025",
    "smtp_tls": "false",
    "email_remetente": "robo@contafacil.test",
    "email_destinatario": "gestor@contafacil.test",
    "dados_dir": "../dados",
    "saida_dir": "saida",
    "estado_dir": "estado",
}


def para_bool(texto: str) -> bool:
    valor = texto.strip().lower()
    if valor in {"true", "1", "sim", "yes"}:
        return True
    if valor in {"false", "0", "nao", "não", "no", ""}:
        return False
    raise ValueError(f"booleano inválido: {texto!r}")


def _converter(tipo: type, texto: str) -> object:
    if tipo is bool:
        return para_bool(texto)
    if tipo is Path:
        caminho = Path(texto)
        return caminho if caminho.is_absolute() else (RAIZ / caminho).resolve()
    return tipo(texto)


def carregar_config() -> Config:
    load_dotenv(RAIZ / ".env", encoding="utf-8")
    valores: dict[str, object] = {}
    for campo in fields(Config):
        nome = campo.name.upper()
        texto = os.getenv(nome, "").strip() or PADROES.get(campo.name, "")
        try:
            valores[campo.name] = _converter(campo.type, texto)
        except ValueError as erro:
            raise ErroConfiguracao(f"{nome}: {erro}") from erro
    return Config(**valores)


def descrever(config: Config) -> list[str]:
    linhas = []
    for campo in fields(config):
        valor = getattr(config, campo.name)
        mostrado = valor
        if any(p in campo.name for p in ("senha", "token")):
            mostrado = "****" if valor else "(não definido)"
        linhas.append(f"{campo.name.upper()} = {mostrado} {type(valor)}")
    return linhas
