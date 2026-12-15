
"""Envio de relatórios por e-mail."""

import logging
import smtplib
from email.message import EmailMessage
from pathlib import Path


def enviar_relatorio(config, caminho_arquivo: Path) -> bool:
    """Envia o relatório Excel como anexo por e-mail."""

    mensagem = EmailMessage()
    mensagem["Subject"] = "Relatório de processamento - ContaFacil"
    mensagem["From"] = config.email_remetente
    mensagem["To"] = config.email_destinatario

    mensagem.set_content(
        "Olá!\n\n"
        "Segue em anexo o relatório de processamento das faturas.\n\n"
        "Atenciosamente,\n"
        "ContaFacilBot"
    )

    caminho_arquivo = Path(caminho_arquivo)

    if not caminho_arquivo.exists():
        logging.error("Arquivo do relatório não encontrado: %s", caminho_arquivo)
        return False

    with caminho_arquivo.open("rb") as arquivo:
        mensagem.add_attachment(
            arquivo.read(),
            maintype="application",
            subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=caminho_arquivo.name,
        )

    try:
        with smtplib.SMTP(config.smtp_host, config.smtp_porta, timeout=10) as servidor:
            if config.smtp_tls:
                servidor.starttls()

            if config.smtp_usuario and config.smtp_senha:
                servidor.login(config.smtp_usuario, config.smtp_senha)

            servidor.send_message(mensagem)

        logging.info("Relatório enviado para %s", config.email_destinatario)
        print("E-mail enviado com sucesso!")
        return True

    except Exception as erro:
        logging.exception("Erro ao enviar e-mail: %s", erro)
        print(f"Erro ao enviar e-mail: {erro}")
        return False
