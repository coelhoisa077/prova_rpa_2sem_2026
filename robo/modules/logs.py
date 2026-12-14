"""Log em console e arquivo rotativo, e mascaramento de dados pessoais."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

FORMATO = "%(asctime)s %(levelname)s [%(threadName)s] %(message)s"


def configurar_logs(saida_dir: Path) -> None:
    pasta = saida_dir / "logs"
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = RotatingFileHandler(
        pasta / "robo.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    logging.basicConfig(
        level=logging.INFO,
        format=FORMATO,
        handlers=[arquivo, logging.StreamHandler()],
        force=True,
    )


def mascarar_email(email: str) -> str:
    usuario, arroba, dominio = email.partition("@")
    if not arroba:
        return "***"
    return f"{usuario[:1]}***@{dominio}"
